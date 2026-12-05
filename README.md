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

## Milestone 2: Deterministic Python Validation Engine

The backend validation engine (`backend/app/`) enforces **NO QUOTE, NO CLAIM** in pure Python before any AI output is trusted:

- **Website checklist (10 decisions)**:
  1. `What is being made`
  2. `Pages`
  3. `Features`
  4. `Who provides content`
  5. `Deadline`
  6. `Definition of done`
  7. `Budget`
  8. `Design references`
  9. `Revisions`
  10. `Hosting/domain`
  - **Decisions 1–6 confirmed** -> `Ready to give a price`
  - **All 10 confirmed** -> `Ready to start`
  - Otherwise -> `Not ready to price`
- **Non-website checklist (5 decisions)**:
  1. `What is being made`
  2. `Deadline`
  3. `Who provides materials`
  4. `Budget`
  5. `Definition of done`
  - **All 5 confirmed** -> `Ready to start` (otherwise `Needs clarification`)
- **Core modules**:
  - `backend/app/constants.py` — canonical checklists and validation limits
  - `backend/app/exceptions.py` — typed errors for empty or oversized requests
  - `backend/app/schemas.py` — Pydantic models for raw extraction and verified results
  - `backend/app/quote_verifier.py` — verbatim quote checker (`verify_exact_quote`)
  - `backend/app/brief_builder.py` — deterministic question generator and brief assembler
  - `backend/app/validator.py` — contradiction detection, quote verification, and readiness evaluator

Run all backend tests (Milestone 1 + Milestone 2):

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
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
