# IELTS Writing Feedback

A Python app for practising IELTS Academic Writing. Submit a Task 1 chart report or a Task 2 essay for an estimated band, feedback on each criterion, and suggested corrections.

https://github.com/user-attachments/assets/0feef78e-b26a-4ad8-96e6-16effa0b8b4b

## How it works

You can practise either task on its own or complete both in order. FastAPI sends your answer to Gemini, along with the chart and its data for Task 1. The backend checks the model's response and averages the four criterion scores, rounding to the nearest half band.

## Run locally

You'll need Python 3.11+, [uv](https://docs.astral.sh/uv/), and a Gemini API key.

```bash
uv sync --locked
test -f .env || cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env` and start the app.

```bash
uv run --locked uvicorn app.main:app
```

Open the address Uvicorn prints. Add `/docs` to see the API.

Run the [tests](tests/test_evaluation.py) with `uv run --locked pytest -q`.
