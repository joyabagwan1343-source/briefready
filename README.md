# BriefReady

BriefReady helps freelancers and small teams turn vague client project messages into structured, verifiable project briefs using a strict **NO QUOTE, NO CLAIM** verification model.

## Project Structure

- `frontend/` — React + TypeScript + Vite web application
- `backend/` — Python + FastAPI API and verification engine

## Milestone 1: Local Setup & Health Check

### 1. Backend Setup (Python + FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

### 2. Frontend Setup (React + TypeScript + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Build frontend:

```powershell
cd frontend
npm run build
```

## GitHub & Secret-Safety Workflow

1. Create an empty **Public** repository named `briefready` on GitHub (do not initialize it with a README or `.gitignore`).
2. Connect your local repository and push:
   ```powershell
   git remote add origin https://github.com/<your-username>/briefready.git
   git branch -M main
   git push -u origin main
   ```
3. Before every push, verify no secrets or `.env` files are tracked:
   ```powershell
   git status
   git ls-files
   ```
