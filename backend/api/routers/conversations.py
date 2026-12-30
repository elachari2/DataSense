"""Conversation management routes with strict user isolation."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError

from backend.api.schemas import (
    ConversationCreateRequest,
    ConversationDetailSchema,
    ConversationMessageSchema,
    ConversationSummarySchema,
)
from backend.security.auth import AuthenticatedUser, get_optional_user
from backend.services.conversation_store import (
    create_conversation,
    delete_conversation,
    get_conversation,
    list_conversations,
)

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


@router.get("", response_model=list[ConversationSummarySchema])
def get_conversations(
    dataset_scope: Optional[str] = Query(default=None),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> list[ConversationSummarySchema]:
    try:
        rows = list_conversations(
            owner_id=user.user_id if user is not None else None,
            dataset_scope=dataset_scope,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Historique des conversations momentanément indisponible.",
        ) from exc
    return [ConversationSummarySchema(**r) for r in rows]


@router.post("", response_model=ConversationSummarySchema)
def create_new_conversation(
    request: ConversationCreateRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> ConversationSummarySchema:
    try:
        conv = create_conversation(
            request.dataset_scope,
            request.title,
            owner_id=user.user_id if user is not None else None,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Impossible de créer la conversation.",
        ) from exc
    return ConversationSummarySchema(**conv, message_count=0)


@router.get("/{conversation_id}", response_model=ConversationDetailSchema)
def read_conversation(
    conversation_id: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> ConversationDetailSchema:
    try:
        conv = get_conversation(
            conversation_id,
            owner_id=user.user_id if user is not None else None,
            is_admin=(user is not None and user.role == "admin"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Impossible de charger la conversation.",
        ) from exc

    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable.")

    messages = [
        ConversationMessageSchema(**m) for m in conv.pop("messages", [])
    ]
    return ConversationDetailSchema(**conv, messages=messages)


@router.delete("/{conversation_id}")
def remove_conversation(
    conversation_id: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> dict[str, bool]:
    try:
        deleted = delete_conversation(
            conversation_id,
            owner_id=user.user_id if user is not None else None,
            is_admin=(user is not None and user.role == "admin"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Impossible de supprimer la conversation.",
        ) from exc

    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation introuvable.")
    return {"deleted": True}
