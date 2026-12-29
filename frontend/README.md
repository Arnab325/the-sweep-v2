# The Sweep frontend

The Sweep is a Next.js app-router frontend for the FastAPI backend in `../backend`.

## Run locally

Install Node.js 20.9 or newer first.

1. Start the backend from the `backend` directory:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m uvicorn app.main:app --reload --host localhost
   ```

2. In this directory, install packages and run Next.js:

   ```powershell
   npm install
   npm run dev
   ```

3. Open <http://localhost:3000>. The browser calls the same-origin `/api` path, which Next.js forwards to `http://127.0.0.1:8000` by default. Set `API_PROXY_TARGET` in the frontend server environment if the backend is elsewhere.

## Backend connection

You can set `NEXT_PUBLIC_API_BASE_URL` before building to make the browser call a different backend origin directly. Direct browser connections need the frontend origin in the backend `CORS_ORIGINS` setting. The frontend calls `/api/v1/health`, CSV upload, file analysis and preview, consented cleaning, modeling plan, job report, job preview, and CSV/report download routes.

When using the same-origin proxy, the backend only needs to be reachable from the Next.js server. A publicly deployed frontend and backend must be connected through a reachable server address. Direct browser connections also require the frontend origin in `CORS_ORIGINS`. The UI reports when the API cannot be reached.

## Sign-in required

The workspace checks the stored access token against `/api/v1/auth/me` before rendering. Visitors without a valid session are redirected to `/login`; if the backend is unavailable, the workspace stays blocked and offers a retry. Successful registration signs the new account in and opens the workspace.

## Workflow behavior

- **Auto workspace:** upload → inspect the profile and charts → review proposed cleaning and consent choices → clean → inspect report, preview and downloads.
- **Clean data:** upload → review enabled operations, fill choices and optional type conversions → approve cleaning → inspect fixes and download the result.
- **Analyze data:** upload → explore data quality, charts and preview without modifying the file; optionally create a user-selected X/Y model plan.

Nothing is modified until the user explicitly approves cleaning. The backend retains the original upload.
