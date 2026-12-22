# Checkpoint 01: FastAPI Foundation

**Goal:** a small, tested backend that every later AI feature can live in.
**Started:** 23 December 2026
**Status:** done

## Summary
| Step | What | Done by | Status |
|---|---|---|---|
| 1 | Review the specification and the starting point | Claude | Done |
| 2 | Choose the build order | Claude (proposed) | Done |
| 3 | Set up the Python project | Claude | Done |
| 4 | Add typed settings | Claude | Done |
| 5 | Add the health endpoint | Claude | Done |
| 6 | Create the app | Claude | Done |
| 7 | Add the first test | Claude | Done |
| 8 | Add the async experiment | Claude | Done |
| 9 | Write the theory notes | Claude | Done |
| 10 | Check everything and fix problems | Claude | Done |
| 11 | Push to GitHub | Ismail | Done |
| 12 | Run the app on Windows | Ismail | Done |
| 13 | Build the `echo` endpoint | Ismail, with fixes by Claude | Done |

## Step 1: Review the specification and the starting point
- **What:** Read the master specification and learning goals, then checked the project folder, which was empty.
- **Why:** The build should follow the spec and must not overwrite existing work.
- **Hardware check:** Claude's own check was blocked by a permission rule, so Ismail ran a command and shared the result. It is recorded in Checkpoint 02, Step 1.

## Step 2: Choose the build order
- **What:** Proposed starting with a small backend, then the first LLM call. Login, PostGIS, Docker and CI are added when a feature needs them.
- **Why:** The spec puts all of these in Phase 0, which means a lot of setup before any AI. Nothing is dropped; only the order changes.
- **Trade-off:** Adding login later means revisiting some endpoints.

## Step 3: Set up the Python project
**Files:** `apps/api/pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `.env.example`

- **What:** Created a Python 3.12 project managed by uv.
- **Why each file exists:**
  - `pyproject.toml` lists dependencies and tool settings, like `package.json`.
  - `uv.lock` pins exact versions so every computer installs the same ones, like `package-lock.json`.
  - `.python-version` tells uv which Python to use.
  - `.gitignore` keeps `.venv`, caches and `.env` out of the public repo.
  - `.env.example` shows which settings exist without exposing real values.
- **Why these packages:**
  - `fastapi` is the web framework.
  - `uvicorn` is the server that runs it.
  - `pydantic-settings` reads typed settings.
  - `pytest` runs tests, `httpx2` lets the test client send requests, and `ruff` checks and formats code.
- **Why `apps/api`:** The spec uses one repo for backend and frontend. The frontend will go in `apps/web`. Other folders are created only when needed.

## Step 4: Add typed settings
**File:** `apps/api/app/core/config.py`

- **What:** Added a `Settings` class that reads environment variables starting with `COGNIO_`.
- **Why:** Settings change between computers, but code should not. Typed settings fail early if a value has the wrong type.
- **Why `@lru_cache`:** Settings are built once and reused, not rebuilt on every request.
- **Changed later:** `ollama_base_url` was removed in Checkpoint 02, when the project moved to an online model.

## Step 5: Add the health endpoint
**File:** `apps/api/app/api/health.py`

- **What:** Added `GET /api/v1/health`, which returns the status, app name and environment.
- **Why:** It is the simplest proof that the server works, and deployment tools use endpoints like this to monitor apps.
- **Why `HealthResponse`:** A response model fixes the shape of the reply and documents it in `/docs`.
- **Why `Depends(get_settings)`:** FastAPI supplies the settings, so a test can swap them.

## Step 6: Create the app
**File:** `apps/api/app/main.py`

- **What:** Added `create_app()`, which builds the app and registers the health router under `/api/v1`.
- **Why a function:** Each test can create its own clean app.
- **Why `/api/v1`:** A future version 2 can exist without breaking current users.

## Step 7: Add the first test
**File:** `apps/api/tests/test_health.py`

- **What:** Calls the endpoint with replaced settings and checks the status code and full reply.
- **Why:** It confirms that routing, settings and the response work together, and it warns us if a later change breaks them.

## Step 8: Add the async experiment
**File:** `experiments/async/blocking_vs_async.py`

- **What:** Runs three fake one-second LLM calls in three ways.
- **Why:** LLM apps spend most of their time waiting, so this behaviour matters in every later checkpoint.

| Version | Measured time |
|---|---|
| `sequential` | 3.00s |
| `concurrent` | 1.00s |
| `concurrent_but_blocking` | 3.00s |

- **Lesson:** `gather` helps only when the calls give control back while they wait.

## Step 9: Write the theory notes
**File:** `docs/learning-notes/01-async-python-and-fastapi.md`

- **What:** Added definitions, internal working, terminology, limitations and interview questions.
- **Why:** The learning cycle is theory first, then practice, with notes for revision.

## Step 10: Check everything and fix problems
Claude ran these checks in a Linux workspace on Ismail's computer, not directly in Windows.

| Check | Result |
|---|---|
| `uv run pytest` | 1 passed |
| `uv run ruff check .` | Passed |
| Live call to `/api/v1/health` | Returned `status: ok` |
| `/docs` page | Loaded (200) |

| Problem | Cause | Fix |
|---|---|---|
| Deprecation warning in tests | The test client now prefers `httpx2` over `httpx` | Replaced the package |
| Ruff reported `EXE002` | The mounted Windows folder marks every file as executable | Ignored that one rule in `pyproject.toml` |

## Step 11: Push to GitHub
- **What:** Ismail pushed the code to https://github.com/Ismail-Qadri/cognio-ai as commit `138f48c`.
- **Why each command:**

| Command | Reason |
|---|---|
| `git init -b main` | Starts tracking the folder on a branch called `main` |
| `git remote add origin <url>` | Links the folder to GitHub |
| `git pull origin main` | Brings down the README commit, so the histories match |
| `git add .` | Chooses the files for the next commit |
| `git commit -m "..."` | Saves a snapshot with a message |
| `git push -u origin main` | Uploads it and remembers the destination |

- **Check:** Claude cloned the repo fresh. All 14 new files were there, there was no `.env` file, and the test passed.

## Step 12: Run the app on Windows
Commands to run in PowerShell, from `apps\api`:

    uv sync
    uv run pytest
    uv run uvicorn app.main:app --reload

- **Why:** Passing in Linux does not prove that it works in Windows.
- **Result:** The server ran, and `/docs` worked. Confirmed while testing Checkpoint 02.

## Step 13: Build the `echo` endpoint
**Files:** `apps/api/app/api/echo.py`, `apps/api/app/main.py`, `apps/api/tests/test_echo.py`

- **What:** `POST /api/v1/echo` accepts a prompt of 1 to 4,000 characters and returns it with its character count.
- **Why:** It uses the same request flow as the chat endpoint, without the model, so validation can be learned first.
- **Done by:** Ismail wrote the endpoint, the router registration and the tests, starting from examples. Claude reviewed them and made the last two edits.
- **Check:** `uv run pytest` shows 3 passed, and the Ruff checks pass. Claude ran these in the Linux workspace.

| Problem | Cause | Fix | Fixed by |
|---|---|---|---|
| The valid prompt test failed | The reply had no `character_count` | Added it to `EchoResponse` and to the `return` line | Ismail |
| The empty prompt test failed, although the endpoint was right | The test expected the error wording from Pydantic version 1 | Checked the error `type`, `string_too_short`, instead | Claude |
| `character_count` had an alias identical to its own name | It had no effect | Simplified to `character_count: int` | Claude |

- **Lesson:** A failing test can mean that the code is wrong or that the test is wrong. Compare expected with received before changing either.
- **What I did and learned (Ismail):**
