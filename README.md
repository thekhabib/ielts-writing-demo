# IELTS Writing Practice

A local IELTS Academic Writing practice app. Choose an original question, write a
response, and receive estimated bands, criterion feedback, and corrections from
Gemini. Task 1 and Task 2 can be graded separately.

## Run locally

Install [uv](https://docs.astral.sh/uv/), then run:

```bash
uv sync --locked
cp -n .env.example .env
uv run --locked uvicorn app.main:app
```

Set `GEMINI_API_KEY` in the local `.env` before submitting an answer. Open
<http://127.0.0.1:8000> to practise or <http://127.0.0.1:8000/docs> to inspect the API.
Gemini 3.1 Flash-Lite is called once for each non-empty answer submitted for grading.

## Question bank

`data/questions.json` contains 8 Academic Task 1 questions and 10 Task 2 questions.
The PNGs in `media/charts/` were made from the same values stored in each Task 1
question. The API sends both the visual and its values to Gemini.

## Tests

```bash
uv run --locked pytest -q
```

The suite checks the question bank, chart delivery, scores, and API failures. It
replaces the external Gemini SDK call during automated tests.
