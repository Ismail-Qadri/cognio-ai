# Checkpoint 09: LangGraph and Human Approval

**Goal:** an agent that can change things, but only after a person approves, and that can wait safely.
**Status:** built and tested by Claude (needs pushing to go live)

## Step 1: Test the framework first
- **What:** Paused a small LangGraph program, closed it, and continued it in a new session from the saved file.
- **Found:** After a pause, the whole node runs again from its first line. So nothing may change before `interrupt()`.

## Step 2: Turn the loop into a graph
**File:** `apps/api/app/agents/graph.py`

| Node | Job |
|---|---|
| `ask_model` | Ask the model what to do next |
| `ask_for_approval` | Pause until the person decides |
| `use_tools` | Run the tools and record the results |

- **State** holds only plain data, because it is saved. **Context** holds connections and tools, and is built again on resume.
- **Kept from Checkpoint 08:** the limits, retries and checks. All its tests passed on the new version. The old loop is still in Git, in commit `06c3784`.

## Step 3: Save paused runs
**Files:** `checkpoints.py`, `runs.py`

- **What:** Paused runs are saved in SQLite on the laptop and PostgreSQL online.
- **Why a separate `agent_runs` table:** It records who owns a run and whether it is waiting. Approving takes the run in one database step, so a double click cannot approve twice.
- **Cleaning up:** Finished runs are deleted at once. Runs older than 7 days are removed when that person next uses the agent.

## Step 4: Add notes
**Files:** `note_tools.py`, `app/notes/store.py`, `app/api/notes.py`

- `save_note` needs approval, because it changes something. `read_notes` does not.
- **A safe repeat:** The same note in the same run always gets the same ID, so repeating the step cannot create a copy.
- **The rule is checked twice:** in the graph's route, and again where the tool runs.

## Step 5: Build the approval card and Notes page
**Files:** `apps/web/features/chat/approval-card.tsx`, `apps/web/features/notes/notes-view.tsx`

- The card shows the full content, not only the title, so mistakes can be seen.
- It still works after the page is refreshed.

## Step 6: Test
| Check | Result |
|---|---|
| Backend tests | 132 passed |
| Nothing saved before approval, or after refusal | Passed |
| App restarted between the request and the approval | Continued correctly, also on PostgreSQL with live Gemini |
| Approving twice, or for another person | Refused |
| Browser test with a fake server | Approve, refuse, refresh, second tab, notes and phone width worked |

- **A real mistake that approval would catch:** For "I took 11 days of leave", the model once treated the 11 days as unused and proposed a note with 10,800 instead of 14,400. Earlier, with a slightly different question, it was right.

## Known limits
- One decision covers every action shown on the card.
- If the AI fails after an approval, the note is saved but the final answer is missing.
- The framework makes the backend slower to start, so waking the free server may take longer.

## What I did and learned (Ismail)

