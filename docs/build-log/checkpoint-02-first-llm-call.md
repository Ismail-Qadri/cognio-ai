# Checkpoint 02: First AI Call

**Goal:** send a prompt through the Cognio AI API and get a real AI reply.
**Status:** done

## Step 1: Choose where the model runs
- **First idea:** A small local model through Ollama, because the spec says "local first". The laptop has 15 GB of usable memory, a Ryzen 5 5625U and integrated graphics.
- **Change:** Ismail wants friends to use the app. A local model would need the laptop to stay on all day.
- **Decision:** Use the free tier of the Gemini API. Ollama is not needed now.
- **Trade-offs:** The free tier has usage limits, and Google may use the content to improve its products. Nobody should enter private or company information.
- **Difference from the spec:** The spec says a hosted model must not be mandatory. The gateway in Step 3 keeps a local model possible later.

## Step 2: Store the API key safely
- **What:** Ismail created a key and saved it in `apps/api/.env`.
- **Why:** The repo is public. Git ignores `.env`, while `.env.example` shows the setting names without real values.
- **Why `SecretStr`:** It hides the key if the settings are printed or logged by accident.
- **Fixed by Claude:** `.env.example` had been added to `.gitignore`. That line was removed, because the example file is meant to be shared.

## Step 3: Build the model gateway
**Files:** `app/ai/gateway.py`, `app/ai/gemini.py`

- **What:** `gateway.py` defines what the app needs from any provider. `gemini.py` does it for Gemini.
- **Why:** Only one file knows about Gemini, so changing provider does not affect the rest of the app.
- **Why plain HTTP instead of Google's SDK:** We can see exactly what is sent and received, with one less dependency.
- **Why `store: false`:** It asks Google not to keep the conversation for later retrieval. The free-tier data rule still applies.

## Step 4: Add the chat endpoint
**Files:** `app/api/chat.py`, `app/main.py`

- **What:** `POST /api/v1/chat` accepts a prompt of 1 to 4,000 characters and returns the reply, model name and token counts.
- **Why one shared HTTP client:** It reuses connections instead of opening a new one for each request. `lifespan` opens it at startup and closes it at shutdown.

## Step 5: Handle failures
| Problem | Status | Why |
|---|---|---|
| No key saved | 503 | The server is not ready |
| Free limit reached | 429 | The user should try later |
| Model is busy | 503 | Usually temporary |
| No reply within 60 seconds of waiting | 504 | The provider was too slow |
| Any other provider error | 502 | Details are logged, not shown to users |

## Step 6: Test
- **What:** Added tests for the endpoint and the gateway, using a fake model and a fake network.
- **Why:** Tests should be free, fast and work without internet or a key.

## Step 7: Try the real model and choose one
| Model | Result on 23 December 2026 |
|---|---|
| `gemini-3.8-flash` | Two early calls took 13 to 18 seconds, then two failed because the model was overloaded |
| `gemini-3.5-flash-lite` | Two calls worked, in 5.1 and 1.6 seconds |

- **Decision:** Use `gemini-3.5-flash-lite` by default. `COGNIO_GEMINI_MODEL` in `.env` can change it.
- **Limit of this test:** It was only a few calls, so it shows speed and availability at one moment, not answer quality.

## Step 8: Try it on Windows
- **What:** Ismail called `/api/v1/chat` from `/docs` and got a 200 reply from `gemini-3.5-flash-lite`.
- **Why:** Claude had only tested in a Linux workspace, so this confirms it works in Windows too.

## Before sharing with friends
- Add login and a daily limit per person, because everyone will share one free quota.
- The API is not deployed yet and has no protection, so it should only run locally for now.

## What I did and learned (Ismail)

