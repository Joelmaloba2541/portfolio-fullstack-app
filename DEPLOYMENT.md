# Manual Deployment on Render

This guide walks through deploying the **Portfolio Full-Stack App (Django + React)** on Render **manually via the Render dashboard**, service by service. It does **not** use the Render Blueprint (`render.yaml`) — use this when you want to create and configure each resource yourself.

> The repo also includes `render.yaml` for one-click Blueprint deployment. See README.md for the Blueprint alternative.

---

## Architecture on Render

| Service | Type | Runtime | Source dir | Free tier |
|---------|------|---------|------------|-----------|
| `portfolio-db` | PostgreSQL database | — | — | Yes |
| `portfolio-backend` | Web service | Python 3.11 | `backend_python/` | Yes (spins down after inactivity) |
| `portfolio-frontend` | Static site | Node/Vite | `frontend/` | Yes |
| `portfolio-ai-blog-cron` | Cron job | Python 3.11 | `backend_python/` | Yes |

---

## Prerequisites

1. A **GitHub** account with the repo pushed (private or public).
2. A **Render** account (https://render.com) linked to your GitHub account.
3. Repository structure:

```
.
├── backend_python/   # Django project (portfolio) + core app
├── frontend/         # React (Vite) app
├── render.yaml       # Render Blueprint (not used in this manual guide)
└── DEPLOYMENT.md     # this file
```

---

## Step 0 — Push the code to GitHub

Render deploys from a GitHub repository.

```bash
git add .
git commit -m "Prepare for Render deployment"
git push origin main
```

---

## Step 1 — Create the PostgreSQL database (`portfolio-db`)

The Django backend requires a managed PostgreSQL database on Render.

1. Log in to Render → **New+** → **PostgreSQL**.
2. Configure:
   - **Name:** `portfolio-db`
   - **Database name:** `portfolio`
   - **User:** `portfolio`
   - **Plan:** Free (or paid for production)
3. Click **Create Database**.
4. Once ready, copy the **Internal Connection String** from the database dashboard — you will paste it into the backend service as `DATABASE_URL`.

> The connection string looks like:  
> `postgres://portfolio:<password>@portfolio-db-xxxx.render.com:5432/portfolio`

---

## Step 2 — Create the backend web service (`portfolio-backend`)

1. In Render → **New+** → **Web Service**.
2. Select your GitHub repo and branch (`main`).
3. Configure:
   - **Name:** `portfolio-backend`
   - **Root Directory:** `backend_python`
   - **Runtime:** `Python`
   - **Plan:** Free
   - **Build Command:** `./build.sh`
   - **Start Command:** `gunicorn portfolio.wsgi:application --bind 0.0.0.0:$PORT`
4. Click **Advanced** and add the following **Environment Variables**:

| Key | Value | Notes |
|-----|-------|-------|
| `DATABASE_URL` | (from portfolio-db) | Paste the internal connection string from Step 1 |
| `SECRET_KEY` | `generate` | Let Render generate a secure random value |
| `DEBUG` | `False` | Production mode |
| `ALLOWED_HOSTS` | `.onrender.com` | Allows your Render backend URL |
| `CORS_ALLOWED_ORIGINS` | `https://portfolio-frontend.onrender.com` | Must match your frontend service URL |
| `PYTHON_VERSION` | `3.11.0` | Pins the Python runtime |
| `AI_POST_CRON_SECRET` | `generate` | Secret for manual cron trigger endpoint |
| `OPENAI_API_KEY` | *(optional)* | Enable LLM-generated AI blog posts; leave blank for fallback generator |

5. Click **Create Web Service**.

### What `./build.sh` does
`backend_python/build.sh` runs on every deploy:
1. `pip install -r requirements.txt` — installs Django, DRF, psycopg2-binary, gunicorn, whitenoise, dj-database-url, Pillow.
2. `python manage.py collectstatic --no-input` — collects static files for WhiteNoise.
3. `python manage.py setup` — runs migrations and creates/ensures the default `admin`/`admin` superuser.

## Step 3 — Create the frontend static site (`portfolio-frontend`)

1. In Render → **New+** → **Static Site**.
2. Select your GitHub repo and branch (`main`).
3. Configure:
   - **Name:** `portfolio-frontend`
   - **Root Directory:** `frontend`
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
   - **Plan:** Free
4. Add **Environment Variables**:

| Key | Value |
|-----|-------|
| `VITE_API_URL` | `https://portfolio-backend.onrender.com` |

> Set this to the actual URL of your backend service. If you named the service something else, use `https://<your-service>.onrender.com`.

5. Click **Create Static Site**.

### SPA routing
The frontend is a single-page app (React Router). Render static sites serve `dist/index.html` for all routes via the included `frontend/public/_redirects` file:

```
/*    /index.html   200
```

Render copies `public/` contents into the publish output, so deep links (e.g. `/admin`, `/blog`) resolve correctly after a page refresh.

---

## Step 4 — Create the AI blog cron job (`portfolio-ai-blog-cron`)

The app includes an automated AI blog post generator (`python manage.py generate_ai_post`).

1. In Render → **New+** → **Cron Job**.
2. Select your GitHub repo and branch (`main`).
3. Configure:
   - **Name:** `portfolio-ai-blog-cron`
   - **Root Directory:** `backend_python`
   - **Runtime:** `Python`
   - **Schedule:** `0 8,13,20 * * *` (3 times daily at 08:00, 13:00, 20:00 UTC)
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python manage.py generate_ai_post`
   - **Plan:** Free
4. Add **Environment Variables**:

| Key | Value |
|-----|-------|
| `DATABASE_URL` | (same internal connection string as the backend) |
| `SECRET_KEY` | (same value as backend service) |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `.onrender.com` |
| `PYTHON_VERSION` | `3.11.0` |
| `OPENAI_API_KEY` | *(optional)* |

5. Click **Create Cron Job**.

The cron job runs `python manage.py generate_ai_post`. If `OPENAI_API_KEY` is not configured, it creates a quality fallback post so scheduled posting still works.

### Manually trigger the AI post
There is a secret-protected HTTP endpoint you can call anytime:

```bash
curl -X POST https://portfolio-backend.onrender.com/cron/generate-ai-post \
  -H "Authorization: Bearer <AI_POST_CRON_SECRET>"
```

---

## Step 5 — Link the database to the backend

When you created the backend service in Step 2, you pasted the database connection string into `DATABASE_URL`. If you didn't, or if you recreate the database:

1. Go to the **portfolio-backend** service → **Environment**.
2. Add/edit `DATABASE_URL` = the **Internal Connection String** from `portfolio-db`.
3. Save changes — Render will automatically redeploy the backend.

---

## Step 6 — Verify the deployment

Once all services are live (Render builds automatically on creation):

### 1. Backend health check
Open:
```
https://portfolio-backend.onrender.com/
```
Expected JSON:
```json
{
  "status": "success",
  "message": "Portfolio API v1.0 - Django Backend",
  "endpoints": { ... }
}
```

### 2. Frontend
Open:
```
https://portfolio-frontend.onrender.com
```
The portfolio site should load. Navigate between pages to confirm SPA routing and API calls work.

### 3. Admin panel
Open:
```
https://portfolio-backend.onrender.com/admin/
```
Log in with:
- **Username:** `admin`
- **Password:** `admin`

> ⚠️ Change this password immediately after first login.

### 4. CORS check
Open the browser DevTools console on the frontend and confirm API requests to `https://portfolio-backend.onrender.com` are not blocked by CORS. If they are, verify `CORS_ALLOWED_ORIGINS` in the backend service matches the frontend URL exactly (no trailing slash).
---

## Environment variable reference

### Backend (`portfolio-backend`)

| Variable | Required | Example / Source |
|----------|----------|------------------|
| `DATABASE_URL` | Yes | From `portfolio-db` internal connection string |
| `SECRET_KEY` | Yes | Render-generated or manually set |
| `DEBUG` | Yes | `False` |
| `ALLOWED_HOSTS` | Yes | `.onrender.com` |
| `CORS_ALLOWED_ORIGINS` | Yes | `https://portfolio-frontend.onrender.com` |
| `PYTHON_VERSION` | Yes | `3.11.0` |
| `AI_POST_CRON_SECRET` | Yes | Used to protect `/cron/generate-ai-post` |
| `OPENAI_API_KEY` | No | LLM-generated blog posts |

### Frontend (`portfolio-frontend`)

| Variable | Required | Example |
|----------|----------|---------|
| `VITE_API_URL` | Yes | `https://portfolio-backend.onrender.com` |

### Cron (`portfolio-ai-blog-cron`)

| Variable | Required | Notes |
|----------|----------|-------|
| `DATABASE_URL` | Yes | Same as backend |
| `SECRET_KEY` | Yes | Same as backend |
| `DEBUG` | Yes | `False` |
| `ALLOWED_HOSTS` | Yes | `.onrender.com` |
| `PYTHON_VERSION` | Yes | `3.11.0` |
| `OPENAI_API_KEY` | No | Same as backend |

---

## Important notes for the Free tier

1. **Web services spin down.** The free backend service goes to sleep after ~15 minutes of inactivity. The first request after sleep can take 30+ seconds to wake up. This is normal Render free-tier behavior.
2. **Build minutes.** Render free accounts have limited build hours per month. Avoid unnecessary redeploys.
3. **Ephemeral filesystem.** The `/media` directory (user uploads) is **not persistent** across redeploys on Render's free tier. Uploaded files may be lost when the service restarts. For production, configure an external storage backend (e.g. S3-compatible) via Django storages, or accept that uploads are ephemeral.
4. **Database limits.** The free PostgreSQL plan has row and connection limits. Suitable for a portfolio/demo app.
5. **Custom domains.** You can add a custom domain in each service's Settings → Custom Domains (requires domain ownership verification).

---

## Post-deployment checklist

- [ ] Backend responds at `https://portfolio-backend.onrender.com/`
- [ ] Frontend loads at `https://portfolio-frontend.onrender.com`
- [ ] Frontend can call backend API (no CORS errors)
- [ ] Admin login works with `admin`/`admin`
- [ ] Admin password changed
- [ ] Cron job scheduled and visible in Render dashboard
- [ ] `VITE_API_URL` and `CORS_ALLOWED_ORIGINS` match the actual service URLs

---

## Redeploying after code changes

Render auto-deploys on every `git push` to the connected branch for web services and static sites. Cron jobs also redeploy on push.

```bash
git add .
git commit -m "Your changes"
git push origin main
```

Render will detect the change, rebuild, and restart the affected service automatically. No manual action needed.

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|--------------|-----|
| Build fails: `pip install` error | Missing/wrong `PYTHON_VERSION` or `build.sh` not executable | Ensure `PYTHON_VERSION=3.11.0` is set. `build.sh` is invoked by Render directly, executable bit is not required on Render. |
| `OperationalError` / database connection fails | `DATABASE_URL` missing or wrong | Set `DATABASE_URL` to the **internal** connection string from `portfolio-db`, then redeploy. |
| Frontend API calls fail with CORS error | `CORS_ALLOWED_ORIGINS` doesn't match frontend URL | Update backend env var to exact frontend URL, no trailing slash, redeploy. |
| Frontend shows 404 on refresh | SPA routing not configured | Confirm `frontend/public/_redirects` contains `/* /index.html 200` and publish directory is `dist`. |
| Admin login fails | Superuser not created | `build.sh` runs `python manage.py setup` which creates the admin user. If the DB was created manually, run `python manage.py setup` via the Render shell or redeploy. |
| Cron job doesn't run | Schedule/env mismatch | Verify schedule `0 8,13,20 * * *` and that `DATABASE_URL`/`SECRET_KEY` are set on the cron job. Check cron job logs in Render dashboard. |
| Site is slow on first visit | Free-tier spin-down | Normal for Render free web services. Upgrade to a paid plan to keep the service always on. |

---

## Blueprint alternative

If you prefer single-click deployment, the repo includes `render.yaml` (Render Blueprint). It creates the backend, frontend, database, and cron job in one operation:

1. Push to GitHub.
2. Render → **New+** → **Blueprint** → select your repo.
3. Render provisions all services automatically using the values in `render.yaml`.

Manual steps in this guide produce the same end state as the Blueprint.