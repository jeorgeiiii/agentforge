"""The builder's assistant chat history, one conversation per workflow (/chat/<workflow id>/messages).

Private to people who can edit that workflow. Stored under "assistant:<workflow id>", so it can never reach agent
conversation memory (keys "<graph>|<scope>|<session>" in the same table).
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db
from ..models import ChatMessageRecord, GraphRecord
from ..schemas import ChatMessageCreate, ChatMessageRead
from ..services.authz import can_user_edit_graph
from ..services.common import NotFound

router = APIRouter(prefix="/chat", tags=["chat_messages"])


def _key(db: Session, user_id: int | None, session_id: str) -> str:
    if not session_id.isdigit():
        raise NotFound("Conversation not found.")
    graph = db.get(GraphRecord, int(session_id))
    if graph is None or graph.deleted_at is not None or not can_user_edit_graph(db, user_id, graph):
        raise NotFound("Conversation not found.")
    return f"assistant:{graph.id}"


@router.get("/{session_id}/messages", response_model=list[ChatMessageRead])
def get_chat_history(session_id: str, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    key = _key(db, user_id, session_id)
    return db.scalars(select(ChatMessageRecord).where(ChatMessageRecord.session_id == key)
                      .order_by(ChatMessageRecord.created_at.asc())).all()


@router.post("/{session_id}/messages", response_model=ChatMessageRead, status_code=status.HTTP_201_CREATED)
def save_chat_message(session_id: str, payload: ChatMessageCreate, user_id: int | None = Depends(current_user_id),
                      db: Session = Depends(get_db)):
    record = ChatMessageRecord(session_id=_key(db, user_id, session_id), role=payload.role,
                               content=payload.content, graph_data=payload.graph_data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{session_id}/messages", status_code=status.HTTP_204_NO_CONTENT)
def clear_chat_history(session_id: str, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    db.execute(delete(ChatMessageRecord).where(ChatMessageRecord.session_id == _key(db, user_id, session_id)))
    db.commit()
    return None
