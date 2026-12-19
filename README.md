# AI Career & Resume Analyzer

An AI-assisted career toolkit that analyzes resumes, compares them with job descriptions, identifies skill gaps, and generates actionable career-development recommendations.

## Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic
- **Database:** PostgreSQL (SQLite can be used for local development)
- **AI:** OpenAI API (server-side only)
- **Resume parsing:** PyMuPDF and python-docx
- **Authentication:** JWT access tokens with bcrypt password hashing

## Features

- Register and sign in with email/password
- Upload PDF or DOCX resumes
- Extract resume text and persist structured analysis
- Generate AI feedback, strengths, improvement suggestions, and a career roadmap
- Compare a resume with a pasted job description
- Highlight matched and missing skills
- Review previous analyses from a dashboard

## Repository layout

```text
frontend/   React + TypeScript application
backend/    FastAPI service, AI integration, parsing and persistence
```

## Quick start

### Backend

1. Create a virtual environment and install dependencies:

   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and set your secrets.
3. Start the API:

   ```bash
   uvicorn app.main:app --reload
   ```

API docs: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open http://localhost:5173.

## Environment variables

See `backend/.env.example` and `frontend/.env.example`. Never commit real API keys or production secrets.

## Security notes

- OpenAI requests are made only by the backend; the API key is never sent to the browser.
- Uploaded files are size-limited and validated by extension and content type.
- Resume content is personal data. Use HTTPS and a properly secured database in production.
- AI-generated scores and recommendations are advisory, can be imperfect, and should not be used as the sole basis for hiring decisions.

## Development status

Initial implementation. Configure the environment, run the backend and frontend, and use the API docs to explore the endpoints.

## Run with Docker (API + PostgreSQL)

1. Copy `backend/.env.example` to `backend/.env` and add your OpenAI key and a strong `JWT_SECRET`.
2. Start the database and API with `docker compose up --build`.
3. In a second terminal, run the frontend using the steps above.

The Compose setup starts PostgreSQL and FastAPI. The frontend runs locally with Vite.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

## API overview

- `POST /api/auth/register` — create an account
- `POST /api/auth/login` — receive a bearer token
- `GET /api/auth/me` — current account
- `POST /api/analyze` — upload a resume; optional `job_description` form field
- `GET /api/analyses` — list your recent reports
- `GET /api/analyses/{id}` — retrieve a report owned by the signed-in user

## Production hardening

This is an initial MVP. Before production, add schema migrations, refresh-token/session management, rate limiting, malware scanning, a privacy/retention policy and monitoring. AI scores are indicative feedback, not objective hiring predictions.

## Troubleshooting: analysis does not show a report

1. Confirm the backend is running and open `/api/health` on the backend URL. It should return `{"status":"ok"}`.
2. Set `OPENAI_API_KEY` in the backend environment (never in the frontend). Restart/redeploy the backend after changing it.
3. Set `OPENAI_MODEL` to a model available to your OpenAI project. The default is `gpt-4o-mini`.
4. For a deployed Vercel frontend, add `VITE_API_URL` in **Vercel → Project → Settings → Environment Variables** and set it to the public base URL of the FastAPI backend (for example, `https://your-api.example.com`, without a trailing slash). Redeploy the frontend after changing it.
5. The backend allows localhost and Vercel `.vercel.app` origins by default. For a custom frontend domain, add that exact origin to `CORS_ORIGINS` in the backend environment.
6. Upload a text-based PDF or DOCX under the configured upload limit. Image-only/scanned PDFs need OCR and are not currently supported.

The API now reads `job_description` from the multipart form body, validates and normalizes the AI JSON response, returns a clear error when the AI call fails, and saves reports for authenticated users. Guest analyses are returned to the browser but are not stored in account history.
