# HCLTech Personalized Learning Platform (LearnAI)

Measures what a learner knows through quizzes, compares it with a target career, and builds a learning roadmap that updates as skills improve.

Scores, skill gaps and roadmaps are computed from quiz results by fixed rules. LLMs write questions, study material and tutor replies; they never assign scores.

## Features

- **Career goals:** sixteen tech roles, switchable at any time, each with its own roadmap, created when the goal is saved.
- **Learning roadmap:** prerequisite-aware milestones with locked/unlocked status, a per-milestone checklist (study material, quiz, confirmed level), progress and finish estimate. Re-planned automatically after each quiz, with version history.
- **Skill checklist:** every skill for the role, ticked automatically once quiz results confirm it.
- **Assess & Learn:** adaptive quiz on any skill or topic, followed by a study guide matched to the result, with notes, bookmarks and flashcards.
- **AI tutor:** streaming chat with code, diagrams and math, based on the learner's own progress.
- **Skill explorer and analytics:** interactive skill graph, gaps, career readiness and progress charts.
- **Forgot password:** emailed one-time reset link, for learners and admins.
- **Admin panel:** manage users, skills and career roles, compare learner performance, read the audit log.

## Tech stack

| Layer | Technologies |
| --- | --- |
| Web | Vue 3, TypeScript, Vite, Tailwind CSS 4, Pinia, TanStack Query |
| API | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, LangGraph |
| Database | SQLite (default) or PostgreSQL / Supabase |
| LLM | OpenRouter, Gemini, Ollama or any OpenAI-compatible API, with failover |
| Tests | pytest, Vitest, Playwright, axe-core |

## Quick start

Requires Python 3.12, Node.js 22.22.2+ / 24.15+ / 26+, and access to one LLM provider.

```bash
cp .env.example .env      # set SECRET_KEY and one LLM provider
```

Generate a secret key with `python3 -c "import secrets; print(secrets.token_hex(32))"`.

**API** (http://localhost:8000, docs at `/docs`):

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
mkdir -p data
python -m uvicorn main:app --reload --port 8000
```

**Web** (http://localhost:5173), in a second terminal:

```bash
cd web
npm ci
npm run dev
```

## Configuration

Set in `.env`. See [.env.example](.env.example) for more options.

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Signs login tokens (32+ characters) |
| `ENVIRONMENT` | `development` or `production` |
| `LLM_PROVIDERS` | Providers in priority order, e.g. `anthropic` or `anthropic,openrouter` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Anthropic (Claude); the model defaults to `claude-sonnet-5-5` |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | OpenRouter |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Google Gemini |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_API_KEY` | Ollama (the key is only needed for hosted Ollama) |
| `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL` | OpenAI-compatible API |
| `LLM_LOCAL_ONLY` | `true` keeps learner data away from remote providers |
| `STORE_BACKEND`, `DATABASE_URL` | Set to use PostgreSQL instead of SQLite |
| `ALLOWED_ORIGINS` | Allowed CORS origins (JSON list) |
| `SMTP_USER`, `SMTP_PASSWORD` | Gmail address and App Password for forgot-password emails (`SMTP_HOST`, `SMTP_PORT` for other providers) |
| `APP_URL` | Web app address used in emailed links; required in production |

### PostgreSQL

Local:

```bash
docker compose -f docker-compose.dev.yml up -d
```

```ini
STORE_BACKEND=postgres
DATABASE_URL=postgresql+psycopg://learnai:learnai_dev_only@127.0.0.1:5433/learnai
```

Supabase: copy the **Session pooler** connection string, change its prefix to `postgresql+psycopg://`, set the same two variables, then verify from `backend/` with `python scripts/check_supabase.py`.

## Admin access

The user must already have an account.

```bash
cd backend && source .venv/bin/activate
python scripts/grant_admin.py <email>        # options: --role reviewer, --revoke
```

`admin` has full access; `reviewer` can manage skills and career roles. Admin screens are disabled while `SECRET_KEY` is a sample value and require a sign-in from the last 8 hours.

## Testing

API, from `backend/`:

```bash
source .venv/bin/activate
pip install pytest pytest-asyncio aiosqlite fakeredis
python -m pytest -o asyncio_mode=auto
```

Web, from `web/`:

```bash
npm test
npm run typecheck
npx playwright install chromium && npm run e2e
```

End-to-end tests start their own API, database and mock LLM.

## Deployment

### Vercel

[vercel.json](vercel.json) deploys the web app and API on one domain.

1. Import the repository with the repository root as the root directory.
2. Set `ENVIRONMENT=production`, `SECRET_KEY`, `STORE_BACKEND=postgres`, `DB_BACKEND=sqlite`, `DATABASE_URL`, `LLM_PROVIDERS` with its key and model, and `ALLOW_UNSIGNED_QUIZ=false`.
3. Run `python scripts/check_supabase.py` from `backend/` once to create the tables.
4. Deploy. Keep `regions` in `vercel.json` close to the database.

### Self-hosted

Run `npm run build` in `web/`, serve `web/dist` with unknown paths falling back to `index.html`, and proxy `/api/`, `/auth/` and `/learning/` to the API.

### Production checklist

- Unique `SECRET_KEY` and `ENVIRONMENT=production`
- `ALLOW_UNSIGNED_QUIZ=false`
- `ALLOWED_ORIGINS` limited to your domains
- HTTPS only

## Project structure

```text
backend/     FastAPI service (app/api, app/domains, app/ai), migrations, tests
web/         Vue app (src/), end-to-end tests (e2e/)
contracts/   Test data shared by backend and web
```

## Known limitations

- Coding answers that need execution are not scored (no code sandbox).
- On serverless hosting, rate limits are per instance and long generation jobs can time out.
- The login token is stored in `localStorage`.
- `docker-compose.yml` is outdated; use the setup above.

## Security

Report vulnerabilities privately to the maintainers, not in a public issue.
