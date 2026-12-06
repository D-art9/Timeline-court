# Timeline Court

Build cross-era NBA fantasy lineups and simulate head-to-head matchups, adjusted for how the game was played in each era.

**Live:** [timeline-court.vercel.app](https://timeline-court.vercel.app) · API on Render: `https://timeline-court.onrender.com` (free tier, so the first request after idle can take ~1 minute)

## Features

- **Team Builder**: pick a 5-man lineup (PG, SG, SF, PF, C) from 321 players across 29 seasons (1996-97 to 2024-25) and save it to your account, or keep it on your device as a guest.
- **Matchup Simulator**: two engines.
  - *Rule-based*: offensive/defensive scores built from peak-season stats.
  - *ML*: a PyTorch model that represents each player as a 12-dimensional embedding vector and predicts win probability.
- **Era Analytics**: league-wide averages and trends per era, with player stats translated between eras using Z-score normalization.
- **AI Analyst**: LLM-generated (Gemini by default) matchup breakdowns, roster upgrade ideas, player comparisons and era history answers, grounded in the app's own stats.
- **News feed**: basketball headlines via NewsAPI, cached for 2 hours, with built-in fallback articles.
- JWT auth, per-user saved teams and simulation history.

## Tech stack

| Layer | Stack |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Three.js, GSAP, Framer Motion (Vercel) |
| Backend | Django 6, Django REST Framework, SimpleJWT, gunicorn (Render) |
| ML | PyTorch (CPU) win predictor, `nba_project/ml/` |
| Data | PostgreSQL in production, SQLite locally; Redis cache (optional) |

## Project structure

```
frontend/                 React app
nba_project/
  nba_project/            Django settings and root URLs
  players/                players, season stats, custom teams (+ load_data command)
  matchups/               simulation engines, AI analyst, LLM providers
  league_analytics/       era summaries, comparisons, trends, news
  users/                  register / login (JWT) / profile
  ml/                     embeddings, feature builder, model weights
  data/nba_player_dataset.csv   321 players, 1996-97 to 2024-25 (scripts/build_dataset.py, from stats.nba.com)
  scripts/                      dataset + embedding builders (dev-only, need nba_api)
```

## Run locally

**Backend**

```bash
cd nba_project
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then set DJANGO_DEBUG=True for local dev
python manage.py migrate
python manage.py load_data  # imports data/nba_player_dataset.csv
python manage.py runserver
```

**Frontend**

```bash
cd frontend
npm install
echo "VITE_API_URL=http://127.0.0.1:8000" > .env.local
npm run dev
```

## Environment variables (backend)

| Variable | Required | Notes |
|---|---|---|
| `DJANGO_SECRET_KEY` | **yes, in production** | Signs JWTs. The app refuses to start without it unless `DJANGO_DEBUG=True`. |
| `DJANGO_DEBUG` | no | `True` only for local development. |
| `DATABASE_URL` | prod | Postgres URL. SQLite is used when unset. |
| `ALLOWED_HOSTS` | no | Comma-separated. Render's hostname is added automatically. |
| `CORS_ALLOWED_ORIGINS` | no | Defaults to the Vercel app and localhost. |
| `REDIS_URL` | no | Uses an in-memory cache when unset. |
| `AI_PROVIDER` | no | `gemini` (default), `openai` or `claude`. |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` / `CLAUDE_API_KEY` | for AI Analyst | Key for the chosen provider. |
| `NEWS_API_KEY` | no | Fallback articles are shown when unset. |

## API overview

| Method | Endpoint | Auth |
|---|---|---|
| POST | `/api/users/register/`, `/api/users/login/`, `/api/users/token/refresh/` | public, rate-limited |
| GET | `/api/users/profile/` | JWT |
| GET | `/api/players/`, `/api/players/<id>/`, `/api/players/search/?q=` | public |
| GET/POST | `/api/players/teams/`; GET/DELETE `/api/players/teams/<id>/` | JWT (own teams only) |
| POST | `/api/matchups/simulate/` (`simulation_type`: `ml` or `rule_based`), `/api/matchups/ml/simulate/` | JWT (own teams only) |
| POST | `/api/matchups/guest/simulate/` (two unsaved rosters; same engines, nothing saved) | public, 30/min |
| POST | `/api/matchups/ai/analyze/` | JWT, 15/hour |
| GET | `/api/eras/`, `/api/eras/compare/`, `/api/eras/rankings/`, `/api/eras/trends/`, `/api/players/<id>/era-context/`, `/api/news/` | public |

## Security notes

- No secrets are committed. All keys come from environment variables.
- Users can only read, simulate or delete their own teams.
- Login, registration, AI and news endpoints are rate-limited.
- LLM provider errors are logged on the server and never sent to the client.
