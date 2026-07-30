# AIVOA Complaint Intelligence

An AI-assisted customer complaint intake demo for API/FDF pharmaceutical quality teams.

## Run locally

### Backend
```powershell
cd backend
copy .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). The API has a deterministic demo fallback when `GROQ_API_KEY` is absent. Add a Groq key to enable the `gemma2-9b-it` extraction node.

## Workflow

1. Paste a complaint email or upload a text/PDF-like file.
2. `POST /api/complaints/analyze` runs the LangGraph intake workflow: normalize input → LLM extraction → validation → risk triage → CAPA/duplicate hints.
3. Redux fills the controlled complaint draft and shows the copilot assessment.
4. The reviewer can correct fields and save with `POST /api/complaints`.

`docker-compose.yml` supplies PostgreSQL for persistent deployments. The backend defaults to SQLite solely for a zero-setup demo; set `DATABASE_URL` to the supplied PostgreSQL URL for the required SQL deployment.

## Domain note

This prototype assists triage only. The quality unit retains review, investigation, product impact, and CAPA decisions. It intentionally labels AI output as a recommendation and records source text alongside the structured record.

## BackEnd
cd C:\Users\Swapnali\Desktop\aivoa_assignment\backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

## FrontEnd
cd C:\Users\Swapnali\Desktop\aivoa_assignment\frontend
npm install
npm run dev