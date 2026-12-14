# Portfolio Full-Stack App (Django + React)

A responsive portfolio web app with a **Django REST API** backend and a **React (Vite)** frontend. It includes projects, blog posts, comments, likes, contact messages, and an admin dashboard.

This repo is configured for **Render Blueprint** deployment (`render.yaml`) and includes an automated **AI blog post generator** that runs **3 times per day**.

## What this app includes

- **Django + DRF backend** (`backend_python/`)
  - Session-based auth endpoints (`/auth/*`)
  - Blog posts, projects, comments, likes, contact messages
  - Admin/bootstrap command that creates/ensures the default admin user
- **React + Vite frontend** (`frontend/`)
  - Responsive Bootstrap UI
  - Portfolio pages, blog, auth pages, admin pages
- **AI blog automation**
  - Management command: `python manage.py generate_ai_post`
  - Render Cron job scheduled 3x daily (UTC)
  - Uses OpenAI if `OPENAI_API_KEY` is configured, otherwise a built-in fallback generator

## Default admin account (created automatically)

On startup/setup the backend ensures this superuser exists:

- **Username:** `admin`
- **Password:** `admin`

> Change this password after deployment.

## Project structure

```text
.
├── backend_python/      # Django project (portfolio) + core app
├── frontend/            # React (Vite) app
├── render.yaml          # Render Blueprint (backend + frontend + db + cron)
└── README.md
```

## Local development

### 1) Backend (Django)

```bash
cd backend_python
python -m venv .venv
# Windows:
# .venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python manage.py setup
python manage.py runserver
```

Backend runs at `http://127.0.0.1:8000`.

`python manage.py setup` will:
- run migrations
- create/ensure the `admin` / `admin` superuser
- create a starter blog post if the database is empty

### 2) Frontend (React)

```bash
cd frontend
npm install
```

Create `frontend/.env` for local development:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Then start:

```bash
npm run dev
```

Frontend runs at `http://127.0.0.1:5173`.

## AI blog generation (3 times a day)

Run manually:

```bash
cd backend_python
python manage.py generate_ai_post
```

### Optional environment variables

- `OPENAI_API_KEY` – enables LLM-generated posts
- `OPENAI_MODEL` – defaults to `gpt-4o-mini`
- `AI_POST_AUTHOR` – author username (defaults to `admin`)

If `OPENAI_API_KEY` is not set, the command still creates a quality fallback post so scheduled posting continues to work.

## Deploy on Render (Blueprint)

1. Push this repository to GitHub.
2. In Render, create a new **Blueprint** and select this repo.
3. Render will create:
   - `portfolio-backend` (Django web service)
   - `portfolio-frontend` (static site)
   - `portfolio-db` (PostgreSQL)
   - `portfolio-ai-blog-cron` (cron job)

### Render notes

- Backend build command: `./build.sh` (installs deps, collects static, runs `setup`)
- Backend start command: `gunicorn portfolio.wsgi:application --bind 0.0.0.0:$PORT`
- Frontend build: `npm install && npm run build`
- Frontend publish directory: `dist`

The included `render.yaml` sets:
- `VITE_API_URL=https://portfolio-backend.onrender.com`
- `CORS_ALLOWED_ORIGINS=https://portfolio-frontend.onrender.com`

If Render assigns different service URLs/names, update those two env vars to match.

### Cron schedule

The cron job runs:

```text
0 8,13,20 * * *
```

This means **3 times per day in UTC**. Change the schedule in `render.yaml` if you want a different timezone-aligned posting time.

## Main API endpoints

- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/logout`
- `GET/PATCH /auth/user`
- `GET/POST /posts/`
- `GET/PATCH/DELETE /posts/<id>/`
- `POST /posts/like/`
- `DELETE /posts/unlike/`
- `GET /posts/check_like/`
- `GET/POST /projects/`
- `GET/POST /comments/`
- `POST /contact/`
- `POST /cron/generate-ai-post` (secret-protected manual trigger)

## Responsive design

The frontend uses Bootstrap and responsive layout patterns (container/grid, responsive navbar, fluid images/cards). It is designed to work on mobile, tablet, and desktop screens.
