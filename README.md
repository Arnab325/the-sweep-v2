# The Sweep

The Sweep is a CSV data quality and cleaning application with a FastAPI backend and a Next.js frontend. The web app uploads CSVs, presents the backend profile and charts, collects consent and cleaning choices, then displays the cleaning report and output preview.

## Project layout

```text
The Sweep/
├── backend/                 # Python 3.11+ FastAPI application
│   ├── app/                 # API, services, cleaning engine, schemas
│   ├── tests/               # Backend unit and API tests
│   ├── uploads/             # Original CSVs (created at runtime)
│   ├── processed/           # Cleaned CSVs (created at runtime)
│   ├── reports/             # JSON reports (created at runtime)
│   ├── .env.example
│   └── requirements.txt
└── frontend/                # Next.js app-router interface
```

## Run backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Replace JWT_SECRET in .env with a securely generated random value before use.
python -m uvicorn app.main:app --reload --host localhost
```

API docs: http://localhost:8000/docs and http://localhost:8000/redoc.

## Deploy FastAPI on Render

Create a Render **Web Service** from this repository and configure it as a native Python service:

- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

Add these environment variables in Render. Keep secret values in Render's environment settings, not in GitHub:

- `DATABASE_URL`: Supabase PostgreSQL Session pooler URI, using the `postgresql+psycopg://` scheme and `sslmode=require`.
- `SUPABASE_URL`: Supabase project base URL, without `/rest/v1/`.
- `SUPABASE_SERVICE_ROLE_KEY`: server-only Supabase secret/service-role key.
- `SUPABASE_STORAGE_BUCKET`: `sweep-files`.
- `JWT_SECRET`: a newly generated random value at least 32 characters long.
- `APP_ENV`: `production`.
- `COOKIE_SECURE`: `true`.
- `COOKIE_SAMESITE`: `none` when the frontend and backend use different site domains; use `lax` for local development.
- `FRONTEND_ORIGIN` and `CORS_ORIGINS`: the deployed frontend origin, with no trailing slash.
- `MAX_FILES_PER_USER`: optional; defaults to `10`.
- `GROQ_API_KEY`: optional, only needed for AskLLM.

The service uses Render's `PORT` value. Account, file, job, and report metadata is stored in Supabase PostgreSQL. Raw and cleaned CSVs plus JSON and PDF reports are stored in the private `sweep-files` bucket. The backend uses local files only as temporary processing cache. Oldest files beyond `MAX_FILES_PER_USER` are removed from Storage and PostgreSQL.

## Run frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The browser sends API requests to the frontend's same-origin `/api` path, and Next.js forwards them to `API_PROXY_TARGET` (default `http://127.0.0.1:8000`). Set `API_PROXY_TARGET` in the frontend server environment when the backend runs at another address. For a direct browser connection, set `NEXT_PUBLIC_API_BASE_URL` and allow the frontend origin in the backend `CORS_ORIGINS` setting.

Run tests with `python -m pytest` from `backend/`.

## API workflow

Choose the workflow through multipart field `mode` on upload (`automatic` is the default):

- `automatic`: full profiling and SVG charts, then a proposed cleaning plan. Cleaning starts only after explicit consent.
- `clean_only`: cleaning plan focused on missing values and data fixes; its completed report focuses on what was missing and what changed.
- `analysis_only`: profiling and SVG charts only; the cleaning endpoint is disabled for that upload.

For modes that include cleaning, review the plan, then call `POST /api/v1/files/{file_id}/clean` with `{"consent": true}`. You can override individual `operations` and per-column `missing_values` choices in the same request. Inspect `GET /api/v1/jobs/{job_id}/report`, compare corresponding before/after values with `GET /api/v1/jobs/{job_id}/preview?page=1&page_size=25`, preview with `GET /api/v1/files/{file_id}/preview?cleaned=true`, and download with `GET /api/v1/jobs/{job_id}/download`.

In `automatic` or `analysis_only` mode, users can ask for a user-selected model plan with `POST /api/v1/files/{file_id}/model-plan`, for example `{"target_column":"Outcome","feature_columns":["Age","Region"],"task_type":"auto"}`. The response labels Y as the dependent variable and X as independent variables, flags possible identifiers, constants, high missingness and leakage risks, and suggests baseline algorithms and evaluation metrics. It does not train a model.

Other routes: `GET /api/v1/files/{file_id}/preview`, `GET /api/v1/jobs/{job_id}/report`, `GET /api/v1/jobs/{job_id}/report/download`, and `GET /api/v1/health`.

## AskLLM

AskLLM lets a user ask questions about an uploaded CSV. Configure `GROQ_API_KEY` in `backend/.env`, then restart the backend. The key stays on the backend. With consent, AskLLM sends the user's prompt and a compact dataset summary to Groq: column names and types, row and missing-value counts, distinct-value counts, and numeric aggregates. CSV rows and cell values are not sent. AskLLM creates no vector index or embeddings. The default model is `openai/gpt-oss-120b`; set `GROQ_MODEL` to change it.

## Cleaning behavior

The proposed cleaning plan covers empty rows/columns, duplicates, whitespace, column-name normalization, formula-injection protection, and per-column missing-value strategies. Each missing-value recommendation includes its percentage, rationale, risk level, and proposed fill value. It recommends median for numeric columns and mode for categorical columns with reasonable coverage; for columns with more than 50% missing data, it recommends keeping missing values. The user must explicitly consent before processing. Numeric-text and date parsing are surfaced as suggestions and only run for columns explicitly selected in the consent request; conversion failures become missing values and are reported. Analysis charts include per-column completeness, missing-value counts, numeric distributions, and common category counts. Quality profiling flags possible identifiers, constant columns, high missingness, and possible leakage names; these are heuristics and need user review. Cleaning reports include before/after metrics, per-cell and structural audit events, and validation results. Audit details are capped at 500 events per run, with truncation counts provided. The clean-only report focuses on missing values and applied fixes. The analysis-only mode does not create a cleaned file.

## Future AI modeling scope

A later AI feature can help identify candidate target (Y) and feature (X) columns, distinguish dependent and independent variables, explain likely prediction task types, and guide model training. Version 1 provides a rule-based plan after the user chooses X and Y; it does not automatically select variables or train prediction models. Users must decide the target and prediction goal themselves.

The original upload is stored under a user-scoped UUID path and is never modified. Pandas loads each file into memory; the configured upload limit does not imply unlimited processing capacity.

## Configuration

See `backend/.env.example` for local API configuration. FastAPI keeps account and session records in PostgreSQL, and associates every uploaded file and processing job with its owner. Supabase Storage holds raw and cleaned CSV files plus JSON and PDF reports. The private bucket is accessed by FastAPI with its server-only service-role key; the frontend never receives that key. The backend retains the latest ten files per user by default, controlled by `MAX_FILES_PER_USER`. Existing local SQLite accounts and runtime files are not migrated; users can register fresh accounts against Supabase PostgreSQL.

## Frontend and backend connection

The frontend uses a same-origin Next.js rewrite for local backend requests. If you deploy the frontend and backend separately, set `API_PROXY_TARGET` to an address reachable from the Next.js server. For a direct browser connection, configure `NEXT_PUBLIC_API_BASE_URL` and the backend's allowed CORS origin. See `frontend/README.md` for details.
