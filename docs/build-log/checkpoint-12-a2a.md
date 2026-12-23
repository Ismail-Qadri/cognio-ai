# Checkpoint 12: Agents That Talk to Each Other (A2A)

**Goal:** let a separate agent ask Cognio's places agent for help, safely.
**Status:** built and tested by Claude (off until a key is set)

## Step 1: Publish an agent card
- `/.well-known/agent-card.json` tells other agents what ours can do, where it is and that it needs a key.

## Step 2: Answer other agents
**File:** `apps/api/app/partners/server.py`

| Protection | Why |
|---|---|
| Off without a key of 32 characters or more | Nobody can use it by accident |
| Own limit of 20 questions a day | Strangers can't use up the free AI quota |
| Only public tools | A stolen key can't reach documents, notes or accounts |
| Length limits | Huge messages are refused early |

- It answers with one message instead of a long-running task, because answers take seconds.

## Step 3: Ask other agents
**File:** `apps/api/app/partners/client.py`

- Before sending the key, it checks that the card points to the address we expect. A changed card could otherwise send our key to a stranger.

## Step 4: Build a second agent
**File:** `apps/api/scripts/day_planner.py`

- It plans a day out but knows no places. It asks the places agent for every fact.

## Step 5: Test
| Check | Result |
|---|---|
| All backend tests | 190 passed |
| Two separate programs with live Gemini | Three questions, three answers and a plan |
| Memory of the backend | 187 MB with A2A on |

- **A mistake that got through:** the plan said that the cafe was 870 m from the park. That was the distance from Hazratganj. The checker missed it too.

## How to turn it on
1. Make a key: `uv run python -c "import secrets; print(secrets.token_hex(32))"`
2. Put it in `apps/api/.env` as `COGNIO_A2A_KEY`. Online, add it by hand under Environment in Render.
3. Start the backend, then run the planner in a second terminal.

## Known limits
- The online version was not tested, only the local one.
- One key is shared by all other agents. A real product would give each one its own key.

## What I did and learned (Ismail)

