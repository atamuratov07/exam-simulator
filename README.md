# exam-simulator

A platform for practising exams under real conditions, delivered as a Telegram Mini App. A student opens the bot, picks a test, takes it with the real time limit, and gets a score with the correct answer and a worked solution for every question.

Tests are written as YAML files, checked against a schema and a curated topic list, and imported with one command. The platform knows nothing about a particular exam: question types, time limits, scoring and language all come from the test files.

## What it does

- **Full-length exams.** One question per screen, a grid of question numbers with answered and flagged states, a review of unanswered questions before submitting. The time limit is kept by the server: it keeps running when the app is closed, and the attempt is submitted when it ends.
- **Every answer is saved as soon as it is given**, so closing Telegram loses nothing.
- **Three kinds of questions:** single choice, matching groups (several questions sharing one list of options) and written answers with one or more parts. Written answers are checked automatically: numbers with units and a tolerance, times, coordinates, sets in any order, and text with accepted variants.
- **Results and review:** the score and the share of correct answers per topic, then every question with the student's answer, the correct one and the solution. Past attempts are kept, and the test list can show only the tests already taken.
- **Interface in Uzbek and Russian.** Each test declares its own content language.
- **Usage reports:** students, attempts, completion and scores per test and per source, from events the server records itself.

## Stack

| Part      | Choice                                                                                 |
| --------- | -------------------------------------------------------------------------------------- |
| Backend   | Python 3.13, FastAPI, SQLAlchemy 2.1 (async, psycopg), Alembic, Pydantic v2            |
| Database  | PostgreSQL 18                                                                          |
| Frontend  | React, TypeScript, Vite, Tailwind CSS v4, Telegram Mini Apps SDK, shadcn/ui primitives |
| API types | Generated from the backend's OpenAPI schema with `openapi-typescript`                  |
| Telegram  | Mini App opened from the bot; Bot API called directly over HTTPS                       |
| Packages  | uv (backend), pnpm (frontend)                                                          |
| Tests     | pytest with AnyIO on PostgreSQL; type check and build for the frontend                 |
| Hosting   | Docker Compose on a VPS behind a shared Caddy proxy: api, postgres, nginx              |

## Running locally

Requirements: Docker, uv, pnpm, and a Telegram bot for development (see [docs/DEPLOY.md](docs/DEPLOY.md#telegram)).

```bash
cp .env.example .env                      # fill in the development bot's BOT_TOKEN
docker compose up -d --wait db
cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.cli check ../content/example/geography/sample.yaml
uv run python -m app.cli import ../content/example/geography/sample.yaml
uv run fastapi dev app/main.py            # http://localhost:8000
cd ../web
pnpm install
pnpm dev                                  # http://localhost:5173, /api proxied to the backend
```

In a normal browser the app logs in as a fake development user (`DEV_FAKE_USER=1`). To open it inside Telegram, expose the dev server over HTTPS and set that address as the development bot's Mini App URL (see [docs/DEPLOY.md](docs/DEPLOY.md#development-inside-telegram)).

## Documentation

- [docs/CONVENTIONS.md](docs/CONVENTIONS.md): structure, rules and commands.
- [docs/CONTENT.md](docs/CONTENT.md): the test file format and how to convert a PDF.
- [docs/DEPLOY.md](docs/DEPLOY.md): Telegram setup, production and backups.
- [docs/ROADMAP.md](docs/ROADMAP.md): what may come next.

Test content is not part of this repository: it lives in the private repository `exam-content`, cloned next to this one. Only the invented `content/example/` is committed here.
