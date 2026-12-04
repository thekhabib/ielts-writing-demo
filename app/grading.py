import json
import os
from decimal import ROUND_HALF_UP, Decimal

from dotenv import dotenv_values
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.prompts import grading_prompt
from app.questions import ROOT, Question

MODEL = "gemini-3.1-flash-lite"


class Criterion(BaseModel):
    band: float = Field(ge=0, le=9)
    feedback: str
    evidence: list[str] = Field(max_length=2)

    @field_validator("band")
    @classmethod
    def validate_half_band(cls, value: float) -> float:
        if value * 2 % 1:
            raise ValueError("Band must be a whole or half number.")
        return value


class Correction(BaseModel):
    original: str
    revision: str
    reason: str


class Assessment(BaseModel):
    task: Criterion
    coherence: Criterion
    vocabulary: Criterion
    grammar: Criterion
    corrections: list[Correction]
    next_steps: list[str]


class GradingUnavailable(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(message)


def calculate_band(assessment: Assessment) -> float:
    scores = (assessment.task, assessment.coherence, assessment.vocabulary, assessment.grammar)
    mean = sum(Decimal(str(criterion.band)) for criterion in scores) / len(scores)
    return float((mean * 2).quantize(Decimal("1"), rounding=ROUND_HALF_UP) / 2)


def ground_quotes(assessment: Assessment, answer: str) -> Assessment:
    normalized_answer = " ".join(answer.split())
    for criterion in (assessment.task, assessment.coherence, assessment.vocabulary, assessment.grammar):
        excerpts = (" ".join(excerpt.split()) for excerpt in criterion.evidence)
        criterion.evidence = [
            excerpt for excerpt in excerpts if excerpt and excerpt in normalized_answer
        ]
    assessment.corrections = [
        correction for correction in assessment.corrections
        if (original := " ".join(correction.original.split())) and original in normalized_answer
    ]
    return assessment


def grade(question: Question, answer: str) -> Assessment:
    key = os.environ.get("GEMINI_API_KEY") or dotenv_values(ROOT / ".env").get("GEMINI_API_KEY")
    if not key:
        raise GradingUnavailable(503, "Lokal .env faylida GEMINI_API_KEY qiymatini kiriting.")

    content = [
        types.Part.from_text(
            text=json.dumps(
                {
                    "task_type": question.task_type,
                    "question_category": question.category,
                    "question": question.prompt,
                    "chart_data": question.chart_data,
                    "word_count": len(answer.split()),
                    "candidate_answer": answer,
                },
                ensure_ascii=False,
            )
        )
    ]
    if question.image:
        content.append(
            types.Part.from_bytes(
                data=(ROOT / "media" / question.image).read_bytes(),
                mime_type="image/png",
            )
        )

    try:
        with genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=60000, retry_options=types.HttpRetryOptions(attempts=1)
            ),
        ) as gemini:
            response = gemini.models.generate_content(
                model=MODEL,
                contents=content,
                config=types.GenerateContentConfig(
                    system_instruction=grading_prompt(question.task_type),
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    response_mime_type="application/json",
                    response_json_schema=Assessment.model_json_schema(),
                ),
            )
        assessment = Assessment.model_validate_json(response.text or "")
        return ground_quotes(assessment, answer)
    except errors.APIError as exc:
        if exc.code == 429:
            raise GradingUnavailable(429, "Gemini so‘rov limiti to‘lgan. Keyinroq qayta urinib ko‘ring.") from exc
        if exc.code == 503:
            raise GradingUnavailable(503, "Gemini hozir band. Birozdan keyin qayta urinib ko‘ring.") from exc
        if exc.code in (401, 403):
            raise GradingUnavailable(503, "Gemini kaliti yoki loyiha ruxsatini tekshiring.") from exc
        raise GradingUnavailable(502, "Gemini baholashni yakunlay olmadi. Qayta urinib ko‘ring.") from exc
    except ValidationError as exc:
        raise GradingUnavailable(502, "Gemini natijasi kutilgan formatda kelmadi. Qayta urinib ko‘ring.") from exc
