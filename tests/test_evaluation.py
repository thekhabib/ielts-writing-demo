import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from google.genai import errors

from app.main import app

client = TestClient(app)

criterion = {"band": 6, "feedback": "Asosiy fikrni aniq dalil bilan rivojlantiring.", "evidence": []}
evaluation = {
    "task": criterion,
    "coherence": criterion,
    "vocabulary": criterion,
    "grammar": {"band": 7, "feedback": "Gap tuzilmalari xilma-xil.", "evidence": []},
    "corrections": [],
    "next_steps": ["Ikkinchi dalilga aniq misol qo‘shing."],
}


def test_catalog_has_18_questions_and_8_served_charts():
    questions = client.get("/questions").json()

    assert sum(question["task_type"] == 1 for question in questions) == 8
    assert sum(question["task_type"] == 2 for question in questions) == 10
    assert len({question["id"] for question in questions}) == 18
    for question in questions:
        if question["task_type"] == 1:
            image = client.get(f"/media/{question['image']}")
            assert image.status_code == 200
            assert image.content.startswith(b"\x89PNG\r\n\x1a\n")
        else:
            assert question["image"] is None


@pytest.fixture
def gemini_api(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    with patch("app.grading.genai.Client") as client_factory:
        api = client_factory.return_value.__enter__.return_value.models.generate_content
        api.return_value.text = json.dumps(evaluation)
        yield api


def test_task_2_returns_backend_calculated_band(gemini_api):
    result = client.post(
        "/evaluate", json={"question_id": "t2-01", "answer": "Libraries should remain open."}
    )

    assert result.status_code == 200
    assert result.json()["band"] == 6.5
    assert result.json()["task_type"] == 2
    assert result.json()["assessment"]["task"]["band"] == 6
    gemini_api.assert_called_once()
    content = gemini_api.call_args.kwargs["contents"]
    assert len(content) == 1
    prompt_data = json.loads(content[0].text)
    assert prompt_data["candidate_answer"] == "Libraries should remain open."
    assert prompt_data["question_category"] == "Opinion"
    assert prompt_data["word_count"] == 4


def test_task_1_sends_chart_data_and_the_chart_image(gemini_api):
    result = client.post(
        "/evaluate", json={"question_id": "t1-01", "answer": "Daran recorded a decline overall."}
    )

    assert result.status_code == 200
    assert result.json()["task_type"] == 1
    gemini_api.assert_called_once()
    text, image = gemini_api.call_args.kwargs["contents"]
    prompt_data = json.loads(text.text)
    assert prompt_data["chart_data"]["series"]["Daran"] == [46, 45, 35, 40]
    assert prompt_data["question_category"] == "Line graph"
    assert image.inline_data.mime_type == "image/png"
    assert image.inline_data.data == client.get("/media/charts/t1-01.png").content


def test_unknown_question_and_blank_answers_do_not_call_provider(gemini_api):
    assert client.post("/evaluate", json={"question_id": "missing", "answer": "Text"}).status_code == 404
    assert client.post("/evaluate", json={"question_id": "t2-01", "answer": "  "}).status_code == 422
    gemini_api.assert_not_called()


def test_malformed_gemini_result_cannot_be_used_as_a_score(gemini_api):
    gemini_api.return_value.text = '{"task":{"band":10}}'

    result = client.post("/evaluate", json={"question_id": "t2-01", "answer": "An example."})

    assert result.status_code == 502
    assert "band" not in result.json()


def test_quota_failure_is_reported_to_the_user(gemini_api):
    gemini_api.side_effect = errors.ClientError(429, {"error": {"message": "Quota exceeded"}})

    result = client.post("/evaluate", json={"question_id": "t2-01", "answer": "An example."})

    assert result.status_code == 429
    assert "limit" in result.json()["detail"]
    gemini_api.assert_called_once()


def test_corrections_and_evidence_must_quote_the_submitted_answer(gemini_api):
    assessment = {
        **evaluation,
        "task": {**criterion, "evidence": ["Libraries   should remain", "Invented example"]},
        "corrections": [
            {"original": "remain open", "revision": "stay open", "reason": "Muqobil ibora."},
            {"original": "are closing today", "revision": "close today", "reason": "Bu ibora yo‘q."},
        ],
    }
    gemini_api.return_value.text = json.dumps(assessment)

    result = client.post(
        "/evaluate", json={"question_id": "t2-01", "answer": "Libraries should remain open."}
    )

    assert result.status_code == 200
    grounded = result.json()["assessment"]
    assert grounded["task"]["evidence"] == ["Libraries should remain"]
    assert [item["original"] for item in grounded["corrections"]] == ["remain open"]


def test_invalid_per_criterion_band_is_rejected(gemini_api):
    gemini_api.return_value.text = json.dumps({
        **evaluation, "task": {**criterion, "band": 6.3},
    })

    result = client.post("/evaluate", json={"question_id": "t2-01", "answer": "An example."})

    assert result.status_code == 502
    assert "band" not in result.json()
