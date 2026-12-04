import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, TypeAdapter

ROOT = Path(__file__).resolve().parents[1]


class Question(BaseModel):
    id: str
    task_type: Literal[1, 2]
    category: str
    title: str
    prompt: str
    image: str | None = None
    chart_data: dict | None = None


def load_questions() -> dict[str, Question]:
    questions = TypeAdapter(list[Question]).validate_json(
        (ROOT / "data" / "questions.json").read_text(encoding="utf-8")
    )
    catalog = {question.id: question for question in questions}
    if len(catalog) != len(questions):
        raise ValueError("Question IDs must be unique.")
    return catalog
