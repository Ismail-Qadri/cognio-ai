# Checkpoint 04: Google Sign-in and Daily Limits

**Goal:** only invited people can use Cognio AI, and nobody can use up the free AI quota alone.
**Status:** in progress (Ismail still needs to try a real Google sign-in)

## Step 1: Choose the sign-in method
- **What:** Ismail chose Google sign-in over invite codes and email with passwords, then created a Google client ID.
- **Why:** Friends need no new password, and we never store one.
- **Client ID or client secret?** The ID is public and says which app is asking. We do not need the secret, because the backend only checks signed tokens.

## Step 2: Check Google's token
**File:** `apps/api/app/auth/tokens.py`

- **What:** The backend checks the signature, expiry, issuer, audience and that the email is verified.
- **Why check the audience:** A token made for another website must not work here.
- **Why `sign_in` uses `def`:** Fetching Google's keys can block. FastAPI runs `def` endpoints in a thread, so other requests continue.

## Step 3: Create our own session
**File:** `apps/api/app/api/auth.py`

- **What:** After sign-in, the backend sets a signed cookie that lasts 7 days.
- **Why not keep using Google's token:** It expires quickly, and ours can be sent safely as a cookie.
- **Cookie settings:** `HttpOnly` hides it from JavaScript, `SameSite=Lax` stops other sites using it in POST requests, and `Secure` requires HTTPS once deployed.

## Step 4: Check the invited list
**File:** `apps/api/app/auth/dependencies.py`

- **What:** `COGNIO_ALLOWED_EMAILS` in `.env` lists who may use the app. An empty list lets nobody in.
- **Why check on every request:** Removing someone works as soon as the backend restarts with the new list, even if their cookie is still valid.

## Step 5: Limit messages per day
**File:** `apps/api/app/usage/limiter.py`

- **What:** Each person gets 30 messages a day, set by `COGNIO_DAILY_MESSAGES`. The day changes at midnight UTC, which is 5:30 AM in India.
- **Why one SQL statement:** Checking and counting separately would let messages sent at the same moment pass the limit.
- **Failed replies** are given back. Replies that someone stops still count.
- **Why SQLite now:** It is a file and needs no setup. SQLAlchemy lets us move to PostgreSQL when we deploy.

## Step 6: Connect the website
**Files:** `apps/web/next.config.ts`, `apps/web/features/auth`, `apps/web/lib/api.ts`

- **What:** Added the sign-in screen, sign-out and messages left. The website now passes `/api` calls to the backend.
- **Why pass calls through:** Many browsers block cookies from a different site. This way the browser only sees one site.
- **CORS was removed:** The browser no longer calls the backend directly.
- **Chats are saved separately for each person** using the same browser. Existing chats go to the first person who signs in.

## Step 7: Test
| Check | Result |
|---|---|
| Backend tests | 46 passed |
| Frontend lint and production build | Passed |
| Browser test with a stand-in Google button | Sign-in, uninvited account, sign-out, expired session and phone width worked |
| Real backend and Gemini through the website | Streaming worked, and the message count went from 30 to 29 |
| Real Google sign-in | Not tested yet. Only Ismail can do this |

## Known limits
- Signing out clears the cookie in that browser, but a stolen copy would work until it expires or the person is removed.
- Most free hosts delete local files, so SQLite must be replaced before deployment.

## What I did and learned (Ismail)

