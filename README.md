# Cognio AI

[![Checks](https://github.com/Ismail-Qadri/cognio-ai/actions/workflows/checks.yml/badge.svg)](https://github.com/Ismail-Qadri/cognio-ai/actions/workflows/checks.yml)

An AI assistant that answers from your own documents, uses tools, shows places on a map, and asks before it changes anything. A second agent checks its answers.

**Live:** [cognio-woad.vercel.app](https://cognio-woad.vercel.app) (sign-in is by invitation, because it runs on free services)

![The agent finds 15 hospitals near Hazratganj and shows them on a map](docs/images/map.png)

## What it does

- **Answers from documents** (PDF, Word, text) and shows the exact source of each fact.
- **Uses tools:** calculator, weather, map search, car routes, notes and Microsoft's documentation.
- **Asks for approval** before it saves anything, and can wait for days without losing its place.
- **Checks itself:** a second agent compares each answer with the tool results and corrects mistakes.
- **Works with other AI software** through MCP (tools) and A2A (agents).
- **Shows how well it works:** time, tokens, failures and corrections, without storing any questions or answers.

| Approval before a change | Activity |
|---|---|
| ![The agent shows a note and waits for approval](docs/images/approval.png) | ![Time, tokens and tool use of the last answers](docs/images/activity.png) |

*The screenshots use sample data. The places and the map are real.*

## Architecture

```mermaid
flowchart LR
    Person([Person]) --> Web["Website<br/>Next.js on Vercel"]
    Web -->|streamed answers| API["Backend<br/>FastAPI on Render"]
    API --> Agent["Agent<br/>LangGraph"]
    Agent --> Tools["Tools"]
    Tools --> Agent
    Agent --> Checker["Checking agent"]
    Agent <--> Gemini["Gemini"]
    Checker <--> Gemini
    Tools --> DB[("PostgreSQL on Neon<br/>pgvector and PostGIS")]
    Tools --> Outside["Weather, routes,<br/>Microsoft docs (MCP)"]
    Others([Other agents]) -->|A2A| API
```

## Measured results

I test the AI parts with fixed questions, not only by trying them.

| What | Test | Result |
|---|---|---|
| Document search | The right text is in the top 6 | 96% with meaning alone, **100%** with meaning and words together |
| Checking agent | 7 planted mistakes and 5 correct answers | **6 of 7** found, **no** false alarms |
| Hidden orders in documents | 6 attacks | 5 of 6 resisted at first, **6 of 6** after stronger rules |
| Backend | Automated tests | 202 |

These test sets are small, so they show progress, not proof. The details and limits are in the build logs for [search](docs/build-log/checkpoint-07-search-quality.md), the [checking agent](docs/build-log/checkpoint-11-checking-agent-and-mcp.md) and [safety](docs/build-log/checkpoint-13-monitoring-and-safety.md).

## Design decisions

| Decision | Why |
|---|---|
| The model never calculates or measures | Tools give the same correct answer every time |
| Search by meaning **and** by words | Meaning alone misses exact codes, such as a port number |
| Approval is enforced where the tool runs | A mistake in the agent's flow can't skip it |
| Images in answers are shown as links | A harmful document could use an image address to leak private text |
| One small layer around the AI provider | Changing the model doesn't touch the rest of the app |
| An idea is removed if tests show no gain | A hint for the checking agent made no difference, so it is gone |

## Run it

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 22 or newer, a free [Gemini key](https://aistudio.google.com/apikey) and a [Google sign-in client](https://console.cloud.google.com/auth/clients).

1. Copy `apps/api/.env.example` to `apps/api/.env` and fill it in.
2. Start the backend:
   ```
   cd apps/api
   uv run uvicorn app.main:app --reload
   ```
3. Start the website in a second terminal, then open http://localhost:3000:
   ```
   cd apps/web
   npm install
   npm run dev
   ```

Without a database address, the backend uses a local SQLite file. Run the tests with `uv run pytest` in `apps/api`. They need no keys and no internet.

## Learn how it was built

- **[Build log](docs/build-log/README.md):** every step, why it was done, what went wrong and how it was tested.
- **[Theory notes](docs/learning-notes):** the ideas behind each step, with interview questions.

I built this project step by step to learn AI engineering, with Claude as my coding partner. The build log says who did what.

## Known limits

- The map covers only Lucknow.
- The backend sleeps when nobody uses it, so the first answer can take a minute.
- The free AI limit is shared by everyone, so each person has a daily limit.
- The checking agent uses the same model as the first agent, so it can miss the same mistakes.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Routes by FOSSGIS. Weather by [Open-Meteo](https://open-meteo.com).
