"""Authentication, password hashing, signed bearer tokens, and FastAPI user dependencies."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
import re
import secrets
from typing import Any, Optional
from uuid import uuid4

from fastapi import Depends, Header, HTTPException
from sqlalchemy import text

from backend.config.settings import Settings, get_settings
from src.db import get_engine

USERS_SCHEMA = "user_datasets"
USERS_TABLE = "users"
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_VALID_ROLES = {"user", "admin"}


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified user identity extracted from a signed bearer token or DB lookup."""

    user_id: str
    email: str
    display_name: str
    role: str = "user"


def ensure_users_table(connection) -> None:
    """Create the users table in user_datasets if it does not yet exist."""
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {USERS_SCHEMA}"))
    connection.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {USERS_SCHEMA}.{USERS_TABLE} (
                user_id VARCHAR(32) PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role VARCHAR(20) NOT NULL DEFAULT 'user',
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )


def hash_password(password: str) -> str:
    """Hash a password with scrypt and a per-user 16-byte random salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification against a stored scrypt hash."""
    try:
        scheme, salt_hex, digest_hex = stored_hash.split("$", 2)
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    candidate = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
    )
    return hmac.compare_digest(candidate, expected)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_access_token(
    user: AuthenticatedUser,
    *,
    settings: Optional[Settings] = None,
    ttl_seconds: Optional[int] = None,
) -> str:
    """Create a signed HMAC-SHA256 bearer token."""
    active_settings = settings or get_settings()
    secret = active_settings.security.auth_secret.encode("utf-8")
    now = int(datetime.now(timezone.utc).timestamp())
    lifetime = (
        int(ttl_seconds)
        if ttl_seconds is not None
        else max(60, int(active_settings.security.token_ttl_hours) * 3600)
    )
    payload: dict[str, Any] = {
        "sub": user.user_id,
        "email": user.email,
        "name": user.display_name,
        "role": user.role,
        "iat": now,
        "exp": now + lifetime,
    }
    payload_segment = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    sig = hmac.new(secret, payload_segment.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_segment}.{_b64url_encode(sig)}"


def decode_access_token(
    token: str,
    *,
    settings: Optional[Settings] = None,
) -> AuthenticatedUser:
    """Verify and decode a signed HMAC-SHA256 bearer token."""
    if not isinstance(token, str) or "." not in token:
        raise ValueError("Jeton de session invalide.")
    payload_segment, sig_segment = token.split(".", 1)
    if not payload_segment or not sig_segment:
        raise ValueError("Jeton de session invalide.")

    active_settings = settings or get_settings()
    secret = active_settings.security.auth_secret.encode("utf-8")
    expected_sig = hmac.new(
        secret, payload_segment.encode("ascii"), hashlib.sha256
    ).digest()
    try:
        provided_sig = _b64url_decode(sig_segment)
    except Exception as exc:
        raise ValueError("Jeton de session invalide.") from exc

    if not hmac.compare_digest(expected_sig, provided_sig):
        raise ValueError("Signature du jeton invalide.")

    try:
        payload = json.loads(_b64url_decode(payload_segment).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Contenu du jeton invalide.") from exc

    if not isinstance(payload, dict):
        raise ValueError("Contenu du jeton invalide.")

    now = int(datetime.now(timezone.utc).timestamp())
    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < now:
        raise ValueError("Votre session a expiré. Veuillez vous reconnecter.")

    user_id = str(payload.get("sub") or "").strip()
    email = str(payload.get("email") or "").strip()
    display_name = str(payload.get("name") or email or "").strip()
    role = str(payload.get("role") or "user").strip()
    if not user_id or not email or role not in _VALID_ROLES:
        raise ValueError("Informations utilisateur invalides dans le jeton.")

    return AuthenticatedUser(
        user_id=user_id,
        email=email,
        display_name=display_name,
        role=role,
    )


def register_user(
    email: str,
    password: str,
    display_name: str,
    *,
    role: str = "user",
    settings: Optional[Settings] = None,
) -> AuthenticatedUser:
    """Create a new user account in PostgreSQL."""
    active_settings = settings or get_settings()
    clean_email = (email or "").strip().lower()
    clean_name = " ".join((display_name or "").split())[:100]

    if not _EMAIL_RE.fullmatch(clean_email):
        raise ValueError("Veuillez saisir une adresse e-mail valide.")
    if not clean_name:
        clean_name = clean_email.split("@", 1)[0]
    if not isinstance(password, str) or len(password) < active_settings.security.min_password_length:
        raise ValueError(
            f"Le mot de passe doit contenir au moins {active_settings.security.min_password_length} caractères."
        )
    if role not in _VALID_ROLES:
        raise ValueError("Rôle utilisateur invalide.")

    user_id = uuid4().hex
    pw_hash = hash_password(password)
    engine = get_engine()

    with engine.begin() as connection:
        ensure_users_table(connection)
        existing = connection.execute(
            text(f"SELECT 1 FROM {USERS_SCHEMA}.{USERS_TABLE} WHERE email = :email"),
            {"email": clean_email},
        ).first()
        if existing is not None:
            raise ValueError("Un compte existe déjà avec cette adresse e-mail.")

        connection.execute(
            text(
                f"""
                INSERT INTO {USERS_SCHEMA}.{USERS_TABLE}
                    (user_id, email, display_name, password_hash, role)
                VALUES (:user_id, :email, :display_name, :password_hash, :role)
                """
            ),
            {
                "user_id": user_id,
                "email": clean_email,
                "display_name": clean_name,
                "password_hash": pw_hash,
                "role": role,
            },
        )

    return AuthenticatedUser(
        user_id=user_id,
        email=clean_email,
        display_name=clean_name,
        role=role,
    )


def authenticate_user(email: str, password: str) -> AuthenticatedUser:
    """Verify user credentials against PostgreSQL."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        raise ValueError("Identifiants incorrects.")

    engine = get_engine()
    with engine.begin() as connection:
        ensure_users_table(connection)
        row = connection.execute(
            text(
                f"""
                SELECT user_id, email, display_name, password_hash, role
                FROM {USERS_SCHEMA}.{USERS_TABLE}
                WHERE email = :email
                LIMIT 1
                """
            ),
            {"email": clean_email},
        ).mappings().first()

    if row is None or not verify_password(password, str(row["password_hash"])):
        raise ValueError("Identifiants incorrects.")

    return AuthenticatedUser(
        user_id=str(row["user_id"]),
        email=str(row["email"]),
        display_name=str(row["display_name"]),
        role=str(row["role"]),
    )


def get_user_by_id(user_id: str) -> Optional[AuthenticatedUser]:
    """Fetch a user by ID, or None if not found."""
    if not user_id:
        return None
    engine = get_engine()
    with engine.begin() as connection:
        ensure_users_table(connection)
        row = connection.execute(
            text(
                f"""
                SELECT user_id, email, display_name, role
                FROM {USERS_SCHEMA}.{USERS_TABLE}
                WHERE user_id = :user_id
                LIMIT 1
                """
            ),
            {"user_id": user_id},
        ).mappings().first()
    if row is None:
        return None
    return AuthenticatedUser(
        user_id=str(row["user_id"]),
        email=str(row["email"]),
        display_name=str(row["display_name"]),
        role=str(row["role"]),
    )


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
) -> Optional[AuthenticatedUser]:
    """Extract authenticated user from Bearer token when header is present."""
    if authorization is None or not authorization.strip():
        return None
    parts = authorization.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="En-tête d'authentification invalide.")
    try:
        return decode_access_token(parts[1].strip())
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def get_current_user(
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> AuthenticatedUser:
    """Require an authenticated user."""
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Veuillez vous connecter pour accéder à cette ressource.",
        )
    return user


def require_admin(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Require an administrator account."""
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Accès réservé à l'administration.",
        )
    return user
