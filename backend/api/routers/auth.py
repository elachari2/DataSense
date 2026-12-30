"""Authentication routes (register, login, current user profile)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from backend.api.schemas import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse,
    UserInfoSchema,
)
from backend.security.auth import (
    AuthenticatedUser,
    authenticate_user,
    create_access_token,
    get_current_user,
    register_user,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _to_user_schema(user: AuthenticatedUser) -> UserInfoSchema:
    return UserInfoSchema(
        user_id=user.user_id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
    )


@router.post("/register", response_model=AuthResponse)
def register(request: AuthRegisterRequest) -> AuthResponse:
    try:
        user = register_user(request.email, request.password, request.display_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Service d'authentification momentanément indisponible.",
        ) from exc

    token = create_access_token(user)
    return AuthResponse(access_token=token, user=_to_user_schema(user))


@router.post("/login", response_model=AuthResponse)
def login(request: AuthLoginRequest) -> AuthResponse:
    try:
        user = authenticate_user(request.email, request.password)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Service d'authentification momentanément indisponible.",
        ) from exc

    token = create_access_token(user)
    return AuthResponse(access_token=token, user=_to_user_schema(user))


@router.get("/me", response_model=UserInfoSchema)
def me(user: AuthenticatedUser = Depends(get_current_user)) -> UserInfoSchema:
    return _to_user_schema(user)
