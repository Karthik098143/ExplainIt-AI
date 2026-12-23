import json
import re
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.chat import Conversation, Feedback, Message
from app.schemas import ConversationOut, FeedbackRating, MessageOut


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_conversation_title(prompt: str) -> str:
    """Create a concise, readable conversation title from the first user question."""
    cleaned = re.sub(r"\s+", " ", prompt).strip()
    cleaned = re.sub(
        r"^(please\s+)?(can you\s+)?(could you\s+)?(explain|summarize|simplify|tell me about|what is|what are|how does|how do)\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip(" ?.!:,;")

    source = cleaned or prompt.strip()
    if len(source) > 54:
        truncated = source[:54].rsplit(" ", 1)[0].strip()
        source = f"{truncated}..." if truncated else f"{source[:51]}..."

    return source[0].upper() + source[1:] if source else "New Chat"


def serialize_follow_ups(follow_ups: list[str]) -> str | None:
    if not follow_ups:
        return None
    return json.dumps(follow_ups, ensure_ascii=False)


def deserialize_follow_ups(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item) for item in parsed if str(item).strip()]
    except json.JSONDecodeError:
        pass
    return []


def message_to_out(db: Session, msg: Message) -> MessageOut:
    latest_feedback = db.scalar(
        select(Feedback.rating)
        .where(Feedback.message_id == msg.id)
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .limit(1)
    )
    rating: FeedbackRating | None = (
        latest_feedback if latest_feedback in ("helpful", "not_helpful") else None
    )
    return MessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        content=msg.content,
        mode=msg.mode,
        language=msg.language,
        follow_ups=deserialize_follow_ups(msg.follow_ups),
        feedback_rating=rating,
        created_at=msg.created_at,
    )


def conversation_to_out(db: Session, conv: Conversation) -> ConversationOut:
    count = db.scalar(
        select(func.count(Message.id)).where(Message.conversation_id == conv.id)
    ) or 0
    last_msg = db.scalar(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    )
    preview = None
    if last_msg:
        snippet = re.sub(r"\s+", " ", last_msg.content).strip()
        preview = snippet[:90] + ("..." if len(snippet) > 90 else "")

    return ConversationOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=count,
        preview=preview,
    )


def create_conversation(db: Session, title: str = "New Chat") -> Conversation:
    conv = Conversation(title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def list_conversations(db: Session, query: str | None = None) -> list[ConversationOut]:
    stmt = select(Conversation).order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    if query and query.strip():
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(Conversation.title.ilike(pattern))
    conversations = list(db.scalars(stmt).all())
    return [conversation_to_out(db, conv) for conv in conversations]


def get_conversation_or_none(db: Session, conversation_id: int) -> Conversation | None:
    return db.get(Conversation, conversation_id)


def get_conversation_messages(db: Session, conversation_id: int) -> list[Message]:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    return list(db.scalars(stmt).all())


def get_bounded_context(
    db: Session,
    conversation_id: int,
    max_messages: int,
) -> list[dict[str, str]]:
    """Retrieve the most recent messages for a single conversation in chronological order."""
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(max_messages)
    )
    recent_desc = list(db.scalars(stmt).all())
    recent_asc = list(reversed(recent_desc))
    return [{"role": m.role, "content": m.content} for m in recent_asc]


def add_message(
    db: Session,
    conversation: Conversation,
    role: str,
    content: str,
    mode: str,
    language: str,
    follow_ups: list[str] | None = None,
) -> Message:
    msg = Message(
        conversation_id=conversation.id,
        role=role,
        content=content,
        mode=mode,
        language=language,
        follow_ups=serialize_follow_ups(follow_ups or []),
    )
    conversation.updated_at = utc_now()
    db.add(msg)
    db.add(conversation)
    db.commit()
    db.refresh(msg)
    db.refresh(conversation)
    return msg


def delete_conversation(db: Session, conversation: Conversation) -> None:
    db.delete(conversation)
    db.commit()


def create_feedback(
    db: Session,
    message_id: int,
    rating: FeedbackRating,
    comment: str | None = None,
) -> Feedback:
    feedback = Feedback(message_id=message_id, rating=rating, comment=comment)
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return feedback
