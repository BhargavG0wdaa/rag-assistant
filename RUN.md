# How to Run the RAG Project

One-time setup (venv, dependencies, `.env` keys, MySQL database) is already done.
These are the day-to-day run steps. You need **2 terminal tabs**.

## Step 1 — Ensure MySQL is running
```bash
brew services list | grep mysql      # should say "started"
brew services start mysql            # run only if it's not started
```

## Step 2 — Backend (Terminal Tab 1)
```bash
cd /Users/bhargavgowda/rag_project/backend
source ../.venv/bin/activate
uvicorn app.main:app --reload --port 8000
```
Wait for:
```
✅ All environment variables loaded successfully!
INFO:     Uvicorn running on http://0.0.0.0:8000
```
Leave this tab open (it's the live backend log).

- Backend:    http://localhost:8000
- API docs:   http://localhost:8000/docs
- Health:     http://localhost:8000/health  (should show "config_valid": true)

## Step 3 — Frontend (Terminal Tab 2 — Cmd+T)
```bash
cd /Users/bhargavgowda/rag_project/frontend/vite-project
npm run dev
```
Wait for:
```
➜  Local:   http://localhost:5173/
```
Leave this tab open.

## Step 4 — Open the app
http://localhost:5173

## Stop
Press `Ctrl+C` in each of the two tabs.
(MySQL keeps running as a background service; optional: `brew services stop mysql`.)

---

## Troubleshooting
- **Port already in use:** find and stop the old process:
  ```bash
  lsof -nP -iTCP:8000 -sTCP:LISTEN -t | xargs kill   # backend
  lsof -nP -iTCP:5173 -sTCP:LISTEN -t | xargs kill   # frontend
  ```
- **`config_valid: false`:** an API key is missing/empty in `backend/.env`
  (`GROQ_API_KEY`, `TAVILY_API_KEY`, `PINECONE_API_KEY`).
- **MySQL access denied:** confirm `MYSQL_PASSWORD` in `backend/.env` matches your
  MySQL root password (currently `Root@123`).
- **`ModuleNotFoundError: app`:** make sure you `cd` into `backend/` before running uvicorn.
