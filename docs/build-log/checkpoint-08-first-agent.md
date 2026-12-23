# Checkpoint 08: First AI Agent, Written by Hand

**Goal:** an assistant that chooses tools, uses them, checks the results and then answers.
**Status:** built and tested by Claude and pushed

## Step 1: Learn the real format
- **What:** Tested tool calling with Gemini before writing the loop.
- **Found:** The model sends a hidden "thought signature" with its tool requests. If it is not sent back, the next request is refused.

## Step 2: Write the loop without a framework
**File:** `apps/api/app/agents/loop.py`

- **What:** Ask the model, run the tools it requests, send back the results, and repeat until it answers.
- **Why by hand:** Frameworks such as LangGraph hide this loop. Knowing it makes them easier to use and debug.

| Limit | Value | Why |
|---|---|---|
| Turns | 6 | An agent could otherwise continue forever |
| Tools at once | 5 | Protects the free services |
| Total time | 60 seconds, then it must answer | People should not wait endlessly |
| Time for one tool | 20 seconds | One slow service should not block everything |
| Same request after it worked | Refused, with the earlier result | A common way for agents to get stuck |
| Same request after it failed | One more try | Services often recover |

- **How it always finishes:** The last turn offers no tools, so the model can only answer.

## Step 3: Add three tools
| Tool | File | Safety |
|---|---|---|
| Calculate | `calculator.py` | Allows only listed arithmetic. It never uses `eval()`, which would run any code |
| Check the weather | `weather.py` | Free service without a key. Only a city name is sent |
| Search documents | `document_search.py` | The user's email comes from the session, not the model, so it cannot search other people's documents |

- **Why all tools only read:** A mistake cannot change or delete anything. Tools that act will need human approval.
- **Errors go back to the model as text,** so it can try again or explain the problem.

## Step 4: Show the work
**Files:** `apps/web/features/chat/steps.tsx`, `composer.tsx`

- **What:** People choose Chat, Documents or Agent, and see each step with its result.
- **Why:** An agent's answer is easier to trust when its steps can be checked.

## Step 5: Test
| Check | Result |
|---|---|
| Backend tests | 113 passed |
| Browser test with a fake server | Steps, failure, stop, retry, keyboard and phone width worked |
| Live: 17.5% of 2480, split between 7 | 434 and 62 (correct) |
| Live: warmer city, and by how much | Two weather checks and one subtraction (correct) |
| Live: weather in a made-up city | Said that it could not find it |
| Live: payment for unused leave | Combined two pages, then calculated 14,400 (correct) |

These live checks show that the agent works. They are too few to measure how often it is right.

## Step 6: Fix two problems found in a live run
The weather service was slow during a question about three cities.

| Problem | Cause | Fix |
|---|---|---|
| The agent could not retry a failed request | The "don't repeat work" rule also blocked failures | A failed request can now be tried once more |
| The model used a made-up temperature in a calculation | The instructions did not forbid estimates clearly enough | It must now say that the part cannot be answered |

- **Check:** Claude broke one city's weather on purpose and asked again, twice. Both times the agent said that it could not work out the average of all three.
- **Lesson:** Agents often look fine until a tool fails, so test failures on purpose. Instructions lower the risk of invented values but do not guarantee it.

## Step 7: Fix counting and add Word files
| Problem | Cause | Fix |
|---|---|---|
| The agent said that the 11-phase roadmap has 9 phases | Search returned only part of the document | Search results now say that they are only the closest parts, and a new `read_document` tool reads everything in order |
| Word files could not be added | Only PDF, TXT and MD were supported | Added DOCX, including tables. Damaged files and very large ZIP contents are refused |
| Sources written as [1, 2] were not shown | The website only looked for [1] | It now reads both styles |

- **Check with the PDF that failed:** the roadmap question was right 3 out of 3 times. Counts of portfolio projects (9) and security requirements (16) were also right. 119 backend tests passed.
- **A false success:** The first retest used a Word file and passed, but the agent had not used the new tool. The text had only been split differently. Repeating the exact failing case showed that more work was needed.
- **Lesson:** Retest the exact case that failed, and check how the answer was reached, not only the answer.

## Known limits
- Word files have no fixed pages, so their sources show only the document name.
- Documents mode still searches only. Use Agent mode to count, list everything or summarise.
- One question can make several AI calls, so agent mode uses the shared free quota faster. It counts as one message.
- Text inside a document could still try to mislead the agent. Read-only tools limit the harm.
- Follow-up questions include earlier answers, but not the earlier tool results.

## What I did and learned (Ismail)

