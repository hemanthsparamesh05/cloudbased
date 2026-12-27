# HealthBridge

AI-assisted health insurance claims console (Next.js) + FastAPI fraud-scoring backend.

## Run locally

You need Python 3.11 or newer and Node.js 20.9 or newer.
Open two PowerShell terminals from the repository root.

### 1. Backend (terminal 1)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m ml.sample_dataset
python -m ml.train
python -m uvicorn app.main:app --reload --reload-dir app --reload-dir ml --port 8000
```

API docs: http://127.0.0.1:8000/docs

The `sample_dataset` and `train` lines are only needed once. If PowerShell blocks
`Activate.ps1`, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

### 2. Frontend (terminal 2, from the repository root)

```powershell
npm ci
npm run dev
```

App: http://localhost:3000 (proxies `/api/*` to the backend)

### Demo login

| Field | Value |
|-------|-------|
| Email | `admin@healthbridge.in` |
| Password | `admin123` |
| MFA | `123456` (demo code, also shown on screen) |

Before putting the app online, set `SECRET_KEY` and `DEMO_PASSWORD` for the backend.
See `backend/.env.example`.

## Tests and result charts

With the virtual environment active, in `backend/`:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
python -m ml.evaluate
```

The charts are written to `presentation/`. All training and test data is invented.

## Start again with fresh sample claims

Stop the backend, delete `backend/data/healthbridge.db` and the `backend/data/uploads`
folder, then start it again.

## Optional: Kaggle dataset

1. Download API token from Kaggle → Account → Settings → API  
2. Save as `%USERPROFILE%\.kaggle\kaggle.json`  
3. Run:

```bash
cd backend
python -m scripts.download_kaggle
python -m ml.train --csv data/raw/kaggle_claims_mapped.csv
```

The model that ships with this demo is trained on `ml.sample_dataset`, not on Kaggle data.
Training on another file replaces it.
