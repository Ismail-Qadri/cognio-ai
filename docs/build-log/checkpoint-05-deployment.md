# Checkpoint 05: Put Cognio AI Online

**Goal:** friends can open Cognio AI from a link, for free, without Ismail's laptop.
**Status:** online (a real sign-in and chat on the live site still need confirming)

## Step 1: Choose the services
| Part | Service | Why |
|---|---|---|
| Website | Vercel | Made for Next.js and gives a public HTTPS address |
| Backend | Render | Runs Python from GitHub and reads `render.yaml` |
| Database | Neon | Free PostgreSQL that keeps data when the backend restarts |
| AI model | Gemini API | Already in use |

- **Trade-off:** The free backend sleeps after 15 minutes without visitors, so the next visit can take about a minute.

## Step 2: Move from SQLite to PostgreSQL online
- **Why:** The free backend loses local files when it sleeps, which would reset everyone's daily count.
- **What:** The app uses SQLite on the laptop and PostgreSQL online. Only `COGNIO_DATABASE_URL` changes.
- **`pool_pre_ping`:** Tests a connection before using it, because a sleeping database closes old ones.

## Step 3: Describe the backend in a file
**File:** `render.yaml`

- **Why:** The hosting setup is saved in Git, so it can be reviewed and repeated. This is called infrastructure as code.
- **Secrets are not in the file.** Render asks for them, and creates a new session secret itself.
- **`COGNIO_ENVIRONMENT=production`** makes the login cookie HTTPS-only.

## Step 4: Explain slow starts to visitors
**File:** `apps/web/features/auth/auth-gate.tsx`

- **What:** After 4 seconds, the loading text says that the server is waking up.
- **Why:** Without an explanation, a one-minute wait looks like a broken site.

## Step 5: Test before going online
| Check | Result |
|---|---|
| Backend tests | 49 passed |
| Daily limit on real PostgreSQL with 20 messages at once and a limit of 5 | Exactly 5 allowed |
| Render's build and start commands, run in the Linux workspace | Worked |
| Database restarted while the app was running | The app recovered |

## Step 6: Connect Neon safely
- **What:** Ismail created a Neon project. Neon suggested an automatic setup, but we only take its database address.
- **Why not the automatic setup:** It adds a second config and saves the password as `DATABASE_URL` in the project root. Cognio AI already supports PostgreSQL through `COGNIO_DATABASE_URL`.
- **Problem found:** The root of this public repo did not ignore `.env` files. A root `.gitignore` now does.
- **New tool:** `apps/api/scripts/check_database.py` tests a hosted database without saving its address.
- **Why the laptop still uses SQLite:** Local tests then cannot change your friends' real message counts.

## Step 7: Set up the services (Ismail)
1. Neon: create the database.
2. Render: deploy the backend.
3. Vercel: deploy the website.
4. Google: allow the new website address.

- **Backend address:** https://cognio-api.onrender.com
- **Website address:** https://cognio-woad.vercel.app

## Step 8: Fix the first deployment
| Problem | Cause | Fix |
|---|---|---|
| Render could not find `render.yaml` | The file had not been pushed to GitHub | Pushed it, then selected Retry |
| The website showed `DNS_HOSTNAME_RESOLVED_PRIVATE` for `/api` calls | `API_URL` was not set when the website was built, so it used the laptop address `127.0.0.1` | Set `API_URL` in Vercel and redeployed |

- **Lesson:** Next.js reads `API_URL` while building, so changing it needs a new deployment.

## Step 9: Check the live site
| Check | Result |
|---|---|
| Website reaches the backend | Yes |
| Chat without signing in | Refused (401) |
| Fake Google token | Refused (401) |

## What I did and learned (Ismail)

