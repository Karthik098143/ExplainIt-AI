from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database import Base, get_db
from app.main import app
from app.routes.chat import get_ai_service
from app.services.gemini_service import GeminiService


@pytest.fixture()
def test_db(tmp_path):
    db_file = tmp_path / "test_explainit.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()
    engine.dispose()


def make_mock_client(reply_text: str):
    mock_client = MagicMock()
    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text=reply_text,
    )
    return mock_client


def test_health_endpoint(test_db):
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["provider"] == "Gemini"
    assert data["database_connected"] is True
    assert len(data["modes"]) == 6
    assert set(data["languages"]) == {"English", "Kannada", "Hindi", "Tamil", "Telugu"}


def test_empty_message_rejected(test_db):
    mock_client = make_mock_client("Hello")
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="AIza-test", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post("/api/chat", json={"message": "   \n\t  ", "mode": "simple", "language": "English"})
    assert res.status_code == 422


def test_missing_api_key_handled(test_db):
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="", GEMINI_MODEL="gemini-3.5-flash-lite"),
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post("/api/chat", json={"message": "What is AI?", "mode": "simple", "language": "English"})
    assert res.status_code == 503
    assert res.json()["detail"]["code"] == "missing_api_key"


def test_invalid_api_key_handled(test_db):
    mock_client = MagicMock()
    mock_client.interactions.create.side_effect = genai_errors.APIError(
        401,
        {"error": {"code": 401, "message": "API key not valid", "status": "UNAUTHENTICATED"}},
    )
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="bad-key", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post("/api/chat", json={"message": "What is AI?", "mode": "simple", "language": "English"})
    assert res.status_code == 401
    assert res.json()["detail"]["code"] == "invalid_api_key"


def test_insufficient_quota_handled(test_db):
    mock_client = MagicMock()
    mock_client.interactions.create.side_effect = genai_errors.APIError(
        429,
        {"error": {"code": 429, "message": "Quota exceeded for quota metric", "status": "RESOURCE_EXHAUSTED"}},
    )
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post("/api/chat", json={"message": "What is AI?", "mode": "simple", "language": "English"})
    assert res.status_code == 402
    assert res.json()["detail"]["code"] == "insufficient_quota"


def test_timeout_handled(test_db):
    mock_client = MagicMock()
    mock_client.interactions.create.side_effect = TimeoutError("timed out")
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post("/api/chat", json={"message": "What is AI?", "mode": "simple", "language": "English"})
    assert res.status_code == 504
    assert res.json()["detail"]["code"] == "timeout"


@pytest.mark.parametrize(
    "mode,expected_marker",
    [
        ("simple", "SIMPLE MODE"),
        ("detailed", "DETAILED MODE"),
        ("examples", "EXAMPLES MODE"),
        ("analogy", "ANALOGY MODE"),
        ("step_by_step", "STEP-BY-STEP MODE"),
        ("summary", "SUMMARY MODE"),
    ],
)
def test_all_six_modes_send_distinct_instructions(test_db, mode, expected_marker):
    mock_client = make_mock_client(
        "Explanation body.\n\n<<<FOLLOW_UPS>>>\n[\"Q1?\", \"Q2?\", \"Q3?\"]\n<<<END_FOLLOW_UPS>>>"
    )
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post(
        "/api/chat",
        json={"message": "Explain APIs", "mode": mode, "language": "Kannada"},
    )
    assert res.status_code == 200
    payload = res.json()
    assert payload["assistant_message"]["content"] == "Explanation body."
    assert payload["follow_up_questions"] == ["Q1?", "Q2?", "Q3?"]

    call_kwargs = mock_client.interactions.create.call_args.kwargs
    assert expected_marker in call_kwargs["system_instruction"]
    assert "Kannada" in call_kwargs["system_instruction"]


def test_multiturn_context_isolation_persistence_feedback_and_deletion(test_db):
    mock_client = make_mock_client("AI stands for Artificial Intelligence.")
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)

    r1 = client.post(
        "/api/chat",
        json={"message": "What is artificial intelligence?", "mode": "simple", "language": "English"},
    )
    assert r1.status_code == 200
    conv1_id = r1.json()["conversation"]["id"]
    msg1_id = r1.json()["assistant_message"]["id"]

    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text="A voice assistant is one example.",
    )
    r2 = client.post(
        "/api/chat",
        json={
            "conversation_id": conv1_id,
            "message": "Give me an example.",
            "mode": "examples",
            "language": "English",
        },
    )
    assert r2.status_code == 200
    turn2_input = mock_client.interactions.create.call_args.kwargs["input"]
    assert len(turn2_input) == 3
    assert turn2_input[0]["type"] == "user_input"
    assert turn2_input[0]["content"][0]["text"] == "What is artificial intelligence?"

    r3 = client.post(
        "/api/chat",
        json={"message": "What is cloud computing?", "mode": "simple", "language": "Hindi"},
    )
    assert r3.status_code == 200
    conv2_id = r3.json()["conversation"]["id"]
    assert conv2_id != conv1_id
    conv2_input = mock_client.interactions.create.call_args.kwargs["input"]
    assert len(conv2_input) == 1
    assert conv2_input[0]["content"][0]["text"] == "What is cloud computing?"

    fb_res = client.post("/api/feedback", json={"message_id": msg1_id, "rating": "helpful"})
    assert fb_res.status_code == 201
    assert fb_res.json()["rating"] == "helpful"

    hist = client.get(f"/api/conversations/{conv1_id}/messages")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 4
    assert hist.json()["messages"][1]["feedback_rating"] == "helpful"

    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text="Regenerated example response.",
    )
    last_assistant_id = hist.json()["messages"][-1]["id"]
    regen = client.post(
        "/api/chat",
        json={
            "conversation_id": conv1_id,
            "message": "Regenerate",
            "mode": "analogy",
            "language": "English",
            "regenerate": True,
            "target_message_id": last_assistant_id,
        },
    )
    assert regen.status_code == 200
    assert regen.json()["assistant_message"]["content"] == "Regenerated example response."

    del_res = client.delete(f"/api/conversations/{conv1_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/conversations/{conv1_id}/messages").status_code == 404


@pytest.mark.parametrize(
    "action,expected_marker",
    [
        ("summarize", "TEXT SUMMARIZER"),
        ("simplify", "TEXT SIMPLIFIER"),
        ("key_points", "KEY POINTS EXTRACTOR"),
        ("more_examples", "EXAMPLE GENERATOR"),
        ("explain_further", "EXPLAIN FURTHER"),
    ],
)
def test_utility_actions_and_search(test_db, action, expected_marker):
    mock_client = make_mock_client("Utility response.")
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post(
        "/api/chat",
        json={
            "message": "Photosynthesis converts sunlight into chemical energy.",
            "mode": "simple",
            "language": "Tamil",
            "action": action,
        },
    )
    assert res.status_code == 200
    call_kwargs = mock_client.interactions.create.call_args.kwargs
    assert expected_marker in call_kwargs["system_instruction"]
    assert "Tamil" in call_kwargs["system_instruction"]

    search_res = client.get("/api/conversations", params={"q": "Photosynthesis"})
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1


def test_request_size_limit_rejected(test_db):
    client = TestClient(app)
    oversized = "x" * 1_100_000
    res = client.post(
        "/api/chat",
        json={"message": oversized, "mode": "simple", "language": "English"},
    )
    assert res.status_code == 413
    assert res.json()["detail"]["code"] == "payload_too_large"


def test_streaming_chat_endpoint(test_db):
    mock_client = MagicMock()
    mock_client.interactions.create.return_value = iter(
        [
            SimpleNamespace(event_type="step.delta", delta=SimpleNamespace(type="text", text="Hello ")),
            SimpleNamespace(event_type="step.delta", delta=SimpleNamespace(type="text", text="world!")),
            SimpleNamespace(
                event_type="step.delta",
                delta=SimpleNamespace(
                    type="text",
                    text='\n\n<<<FOLLOW_UPS>>>\n["Q1?", "Q2?", "Q3?"]\n<<<END_FOLLOW_UPS>>>',
                ),
            ),
            SimpleNamespace(
                event_type="interaction.completed",
                interaction=SimpleNamespace(status="completed"),
            ),
        ]
    )
    service = GeminiService(
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.5-flash-lite"),
        client=mock_client,
    )
    app.dependency_overrides[get_ai_service] = lambda: service

    client = TestClient(app)
    res = client.post(
        "/api/chat/stream",
        json={"message": "Say hello", "mode": "simple", "language": "English"},
    )
    assert res.status_code == 200
    assert "event: delta" in res.text
    assert "event: done" in res.text
    assert "Hello world!" in res.text
