# Checkpoint 11: A Checking Agent and MCP

**Goal:** catch the agent's mistakes, and connect to tools outside Cognio AI.
**Status:** built and tested by Claude (needs pushing to go live)

## Step 1: Add a second agent that checks answers
**Files:** `apps/api/app/agents/checker.py`, `review` in `graph.py`

- **Why:** the first agent had written 749 m when the tool said 739 m.
- **How:** the checker sees the conversation, the tool results and the answer. If it reports a mistake, the first agent corrects the answer once, and the website replaces it.
- **If the check fails:** the answer stays, with a clear note that it wasn't checked.
- **When it is skipped:** when no tool was used, because there is nothing to compare with.

## Step 2: Prove that it helps
**File:** `apps/api/evaluation/checker.py`

| Version | Mistakes found | False alarms |
|---|---|---|
| With a list of suspicious numbers from code | 6 of 7 | 0 of 5 |
| Without that list | 6 of 7 | 0 of 5 |

- The list made no difference, so that code was removed.
- The missed mistake was a calculation that used the wrong number of days.

## Step 3: Use an outside tool through MCP
**File:** `apps/api/app/agents/docs_tool.py`

- The agent can search Microsoft's documentation. The server is free and needs no key.
- We write the tool's description ourselves and allow one tool by name, so a change at the server can't give our agent new powers.

## Step 4: Share our tools through MCP
**File:** `apps/api/app/mcp_server.py`

Other AI apps on this computer can use the map. In Claude Desktop, open Settings, Developer, Edit Config, and add this inside the outer braces. Then restart the app.

```json
"mcpServers": {
  "cognio-places": {
    "command": "uv",
    "args": ["--directory", "C:\\Users\\iq171\\OneDrive\\Desktop\\Cognio-AI\\apps\\api", "run", "python", "-m", "app.mcp_server"]
  }
}
```

If `mcpServers` is already there, add only the `cognio-places` part to it.

## Step 5: Fix a wrong date
- **Found by the checker:** the agent gave the temperatures for 23 December when it was already 24 December in Lucknow.
- **Cause:** we told it the date in UTC. The website now sends the reader's time zone.

## Step 6: Test
| Check | Result |
|---|---|
| Correcting, failing and skipping the check | Passed |
| Documentation search and three other live questions | Worked |
| Our MCP server, started as a separate program | Worked on Linux |
| Browser test with a fake server | Correction, warning and refresh worked |

## Known limits
- The checker uses the same model, so it can miss what the first agent missed.
- Every checked answer needs at least one more AI call.
- The MCP server was not tested in Claude Desktop on Windows.

## What I did and learned (Ismail)

