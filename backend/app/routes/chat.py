import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models.chat import Message
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationMessagesOut,
    ConversationOut,
    FeedbackCreate,
    FeedbackOut,
    HealthOut,
)
from app.services import conversation_service, pdf_service
from app.services.gemini_service import GeminiService
from app.services.prompts import AIServiceError, MODE_INSTRUCTIONS

router = APIRouter(prefix="/api", tags=["ExplainIt AI"])

SUPPORTED_LANGUAGES = ["English", "Kannada", "Hindi", "Tamil", "Telugu"]


def get_ai_service(settings: Settings = Depends(get_settings)) -> GeminiService:
    return GeminiService(settings=settings)


@router.get("/health", response_model=HealthOut)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthOut:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return HealthOut(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        provider="Gemini",
        database_connected=db_ok,
        ai_configured=bool((settings.gemini_api_key or "").strip()),
        model=settings.resolved_model,
        modes=list(MODE_INSTRUCTIONS.keys()),
        languages=SUPPORTED_LANGUAGES,
    )


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate | None = None,
    db: Session = Depends(get_db),
) -> ConversationOut:
    title = payload.title if payload else "New Chat"
    conv = conversation_service.create_conversation(db, title=title)
    return conversation_service.conversation_to_out(db, conv)


@router.get("/conversations", response_model=list[ConversationOut])
def get_conversations(
    q: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    return conversation_service.list_conversations(db, query=q)


@router.get("/conversations/{conversation_id}/messages", response_model=ConversationMessagesOut)
def get_conversation_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
) -> ConversationMessagesOut:
    conv = conversation_service.get_conversation_or_none(db, conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found.",
        )

    messages = conversation_service.get_conversation_messages(db, conversation_id)
    return ConversationMessagesOut(
        conversation=conversation_service.conversation_to_out(db, conv),
        messages=[conversation_service.message_to_out(db, m) for m in messages],
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_200_OK)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    conv = conversation_service.get_conversation_or_none(db, conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found.",
        )
    for doc in list(conv.documents):
        pdf_service.delete_stored_pdf(settings, doc.stored_filename)
    conversation_service.delete_conversation(db, conv)
    return {"deleted": True, "conversation_id": conversation_id}


def _prepare_chat_turn(
    payload: ChatRequest,
    db: Session,
    settings: Settings,
):
    """Resolve or create conversation, handle regeneration/user message, and return bounded history."""
    created_conv = False
    if payload.conversation_id is not None:
        conv = conversation_service.get_conversation_or_none(db, payload.conversation_id)
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation {payload.conversation_id} not found.",
            )
    else:
        conv = conversation_service.create_conversation(
            db,
            title=conversation_service.generate_conversation_title(payload.message),
        )
        created_conv = True

    user_msg: Message | None = None
    if payload.regenerate:
        all_msgs = conversation_service.get_conversation_messages(db, conv.id)
        if payload.target_message_id is not None:
            target = next((m for m in all_msgs if m.id == payload.target_message_id), None)
            if not target or target.role != "assistant":
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Target assistant message not found in this conversation.",
                )
            target_idx = all_msgs.index(target)
            preceding_users = [m for m in all_msgs[:target_idx] if m.role == "user"]
            if not preceding_users:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No preceding user prompt found to regenerate.",
                )
            user_msg = preceding_users[-1]
            db.delete(target)
            db.commit()
        else:
            user_msgs = [m for m in all_msgs if m.role == "user"]
            if user_msgs:
                user_msg = user_msgs[-1]
            if all_msgs and all_msgs[-1].role == "assistant":
                db.delete(all_msgs[-1])
                db.commit()

    created_user_msg = False
    if user_msg is None:
        if conv.title == "New Chat":
            existing_msgs = conversation_service.get_conversation_messages(db, conv.id)
            if not existing_msgs:
                conv.title = conversation_service.generate_conversation_title(payload.message)
                db.add(conv)
                db.commit()
                db.refresh(conv)

        user_msg = conversation_service.add_message(
            db=db,
            conversation=conv,
            role="user",
            content=payload.message,
            mode=payload.mode,
            language=payload.language,
        )
        created_user_msg = True

    history = conversation_service.get_bounded_context(
        db=db,
        conversation_id=conv.id,
        max_messages=settings.max_history_messages,
    )
    return conv, user_msg, created_conv, created_user_msg, history


def _rollback_failed_turn(db: Session, conv, user_msg: Message, created_conv: bool, created_user_msg: bool) -> None:
    if created_conv:
        conversation_service.delete_conversation(db, conv)
    elif created_user_msg:
        db.delete(user_msg)
        db.commit()


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_service: GeminiService = Depends(get_ai_service),
) -> ChatResponse:
    conv, user_msg, created_conv, created_user_msg, history = _prepare_chat_turn(
        payload, db, settings
    )

    try:
        generated = ai_service.generate_explanation(
            history=history,
            mode=payload.mode,
            language=payload.language,
            action=payload.action,
            include_follow_ups=payload.include_follow_ups,
        )
    except AIServiceError as exc:
        _rollback_failed_turn(db, conv, user_msg, created_conv, created_user_msg)
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    assistant_msg = conversation_service.add_message(
        db=db,
        conversation=conv,
        role="assistant",
        content=generated.content,
        mode=payload.mode,
        language=payload.language,
        follow_ups=generated.follow_ups,
    )

    return ChatResponse(
        conversation=conversation_service.conversation_to_out(db, conv),
        user_message=conversation_service.message_to_out(db, user_msg),
        assistant_message=conversation_service.message_to_out(db, assistant_msg),
        follow_up_questions=generated.follow_ups,
        model_used=generated.model_used,
    )


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat/stream")
def chat_stream(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_service: GeminiService = Depends(get_ai_service),
) -> StreamingResponse:
    conv, user_msg, created_conv, created_user_msg, history = _prepare_chat_turn(
        payload, db, settings
    )

    def event_generator():
        try:
            final_generated = None
            for kind, value in ai_service.stream_explanation(
                history=history,
                mode=payload.mode,
                language=payload.language,
                action=payload.action,
                include_follow_ups=payload.include_follow_ups,
            ):
                if kind == "delta":
                    yield _format_sse("delta", {"delta": value})
                elif kind == "done":
                    final_generated = value

            if final_generated is None:
                raise AIServiceError(502, "empty_response", "No response generated.")

            assistant_msg = conversation_service.add_message(
                db=db,
                conversation=conv,
                role="assistant",
                content=final_generated.content,
                mode=payload.mode,
                language=payload.language,
                follow_ups=final_generated.follow_ups,
            )

            chat_res = ChatResponse(
                conversation=conversation_service.conversation_to_out(db, conv),
                user_message=conversation_service.message_to_out(db, user_msg),
                assistant_message=conversation_service.message_to_out(db, assistant_msg),
                follow_up_questions=final_generated.follow_ups,
                model_used=final_generated.model_used,
            )
            yield _format_sse("done", chat_res.model_dump(mode="json"))
        except AIServiceError as exc:
            _rollback_failed_turn(db, conv, user_msg, created_conv, created_user_msg)
            yield _format_sse(
                "error",
                {"status_code": exc.status_code, "code": exc.code, "message": exc.message},
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/feedback", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
) -> FeedbackOut:
    msg = db.get(Message, payload.message_id)
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Message {payload.message_id} not found.",
        )

    fb = conversation_service.create_feedback(
        db=db,
        message_id=payload.message_id,
        rating=payload.rating,
        comment=payload.comment,
    )
    return FeedbackOut.model_validate(fb)
