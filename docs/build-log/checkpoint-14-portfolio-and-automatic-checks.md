# Checkpoint 14: Portfolio and Automatic Checks

**Goal:** people understand the project within a minute, and mistakes are found on every push.
**Status:** built by Claude (needs pushing)

## Step 1: Write the README
**File:** `README.md`

- It shows what the app does, how it is built, what was measured and what doesn't work yet.
- **Why the limits are listed:** test sets of 5 to 28 questions show progress, not proof. Saying so makes the other claims easier to believe.
- The screenshots use sample data, so no private chats are shown.

## Step 2: Run the checks on every push
**File:** `.github/workflows/checks.yml`

| Job | What it does |
|---|---|
| Backend | Checks the style and runs all tests on Python 3.12 |
| Website | Checks the style and the types, and builds the site |

- GitHub runs these for free in public projects, on a clean computer without any keys.
- The job can only read the code. Every action is fixed to one exact version.

## Step 3: Test
| Check | Result |
|---|---|
| Fresh copy from GitHub: backend and website | Passed |
| All 202 backend tests with the internet switched off | Passed |
| README diagram and links inside the project | Worked |
| Workflow file checked with actionlint | Valid |

## Known limits
- The checks use SQLite. PostgreSQL is tested by hand.
- The AI tests (search, checking agent and attacks) are run by hand, because they use the free AI limit and their results can vary.

## What I did and learned (Ismail)

