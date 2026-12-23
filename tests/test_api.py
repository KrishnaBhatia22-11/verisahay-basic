from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def setup_function():
    app.state.ai = None


def test_health():
    response = client.get("/v1/health")
    assert (response.status_code, response.json()["status"]) == (200, "ok")


def test_chat_returns_all_fields():
    response = client.post("/v1/chat", json={"message": "I shared my OTP with a scammer"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "incident_type", "language", "urgency", "reply", "steps", "contacts",
        "next_question", "checked_by", "notice", "guide", "source",
    }
    assert body["contacts"][0]["number"] == "1930"
    assert body["checked_by"] == "fixed_steps"


def test_errors_never_repeat_the_message():
    secret = "PRIVATE-WORDS "
    for payload in ({"message": secret * 500}, {"message": [secret]}, {"text": secret}, {"message": "   "}):
        response = client.post("/v1/chat", json=payload)
        assert response.status_code == 422
        assert "PRIVATE-WORDS" not in response.text
    broken = client.post(
        "/v1/chat", content='{"message": "PRIVATE-WORDS', headers={"Content-Type": "application/json"}
    )
    assert broken.status_code == 422 and "PRIVATE-WORDS" not in broken.text
