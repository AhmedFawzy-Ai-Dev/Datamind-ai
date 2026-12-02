"""Chat sessions, messages, and run persistence."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.graph.state import GraphState
from app.models import AgentRun, ChatSession, Message


def create_session(
    db: Session, *, workspace_id: str, user_id: str, title: str, dataset_id: str | None
) -> ChatSession:
    session = ChatSession(
        workspace_id=workspace_id,
        user_id=user_id,
        title=title or "New analysis",
        dataset_id=dataset_id,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_scoped(db: Session, *, workspace_id: str, session_id: str) -> ChatSession | None:
    return db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id, ChatSession.workspace_id == workspace_id
        )
    )


def list_sessions(db: Session, *, workspace_id: str) -> list[ChatSession]:
    return list(
        db.scalars(
            select(ChatSession)
            .where(ChatSession.workspace_id == workspace_id)
            .order_by(ChatSession.created_at.desc())
        )
    )


def list_messages(db: Session, *, session_id: str) -> list[Message]:
    return list(
        db.scalars(
            select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
        )
    )


def persist_turn(
    db: Session, *, session: ChatSession, user_id: str, question: str, final: GraphState
) -> AgentRun:
    """Record the user message, the run, and the assistant message atomically."""
    validation = final.get("validation") or {}
    run = AgentRun(
        id=final.get("run_id"),
        session_id=session.id,
        workspace_id=session.workspace_id,
        user_id=user_id,
        question=question,
        status=final.get("status", "failed"),
        intent=final.get("capability"),
        final_answer=final.get("final_answer", ""),
        sql=final.get("sql") or None,
        validation=validation,
        tokens_in=final.get("tokens_in", 0),
        tokens_out=final.get("tokens_out", 0),
        cost_usd=final.get("cost_usd", 0.0),
        row_count=final.get("row_count", 0),
    )
    db.add(run)
    db.add(Message(session_id=session.id, role="user", content=question))
    db.add(
        Message(
            session_id=session.id,
            role="assistant",
            content=final.get("final_answer", ""),
            run_id=run.id,
            extra={
                "sql": final.get("sql"),
                "validation": validation,
                "citations": final.get("citations", []),
                "columns": final.get("columns", []),
                "row_count": final.get("row_count", 0),
                "metrics": final.get("metrics", {}),
                "chart_spec": final.get("chart_spec"),
            },
        )
    )
    db.commit()
    db.refresh(run)
    return run
