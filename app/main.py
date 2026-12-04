from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from app.grading import MODEL, Assessment, GradingUnavailable, calculate_band, grade
from app.questions import ROOT, load_questions

app = FastAPI(title="IELTS Writing Practice")
questions = load_questions()


class Submission(BaseModel):
    question_id: Annotated[str, StringConstraints(min_length=1, max_length=32)]
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]


class Evaluation(BaseModel):
    question_id: str
    task_type: int
    model: str
    band: float
    assessment: Assessment


@app.get("/questions")
def list_questions() -> list[dict]:
    return [question.model_dump(exclude={"chart_data"}) for question in questions.values()]


@app.post("/evaluate")
def evaluate(submission: Submission) -> Evaluation:
    question = questions.get(submission.question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Savol topilmadi.")
    try:
        assessment = grade(question, submission.answer)
    except GradingUnavailable as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return Evaluation(
        question_id=question.id,
        task_type=question.task_type,
        model=MODEL,
        band=calculate_band(assessment),
        assessment=assessment,
    )


app.mount("/media", StaticFiles(directory=ROOT / "media"), name="media")
app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
