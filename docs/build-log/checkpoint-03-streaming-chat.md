# Checkpoint 03: Streaming Chat Screen

**Goal:** a chat screen where replies appear as they are written and the AI can follow the conversation.
**Status:** done
**Built by:** Claude

## Step 1: Test how Gemini streams
- **What:** Made one real call with earlier messages and streaming turned on.
- **Why:** The code should match the real format, not a guess.
- **Found:** Replies arrive as events. Some contain internal "thought" data, so only events with text are used.

## Step 2: Add streaming to the backend
**Files:** `app/ai/gateway.py`, `app/ai/gemini.py`, `app/api/chat.py`

- **What:** Added `POST /api/v1/chat/stream`. It accepts up to 40 messages and sends `delta` events, then one `done` or `error`.
- **Why streaming:** People can start reading before the whole reply is ready.
- **Why send all the messages:** The model remembers nothing between calls.
- **Why errors are events:** The 200 status is sent before the reply starts, so a later failure cannot change it.
- **Why limits on messages:** They stop one request from using too much of the free quota.

## Step 3: Allow the website to call the API
**File:** `app/main.py`

- **What:** Added CORS for `http://localhost:3000`, set by `COGNIO_WEB_ORIGIN`.
- **Why:** Browsers stop a page from reading replies from another origin unless that server allows it.
- **Changed later:** Checkpoint 04 removed CORS, because the website now passes calls to the backend.
- **Limit:** CORS is a browser rule, not a login. Other programs can still call the API.

## Step 4: Build the chat screen
**Folder:** `apps/web` (Next.js, TypeScript, Tailwind CSS)

| File | Job |
|---|---|
| `lib/chat-api.ts` | Sends messages and reads the stream |
| `features/chat/use-chat.ts` | Held the conversation. Replaced by `chat-store.ts` in Step 6 |
| `features/chat/composer.tsx` | The question box |
| `features/chat/exchange-view.tsx` | One question and its answer |
| `features/chat/chat.tsx` | Puts the page together |

- **Why `fetch` and not `EventSource`:** `EventSource` can only send GET requests, and we need to POST the conversation.
- **Why only the last 10 exchanges are sent:** It keeps each call small.
- **Why no React Query or Zustand yet:** One hook is enough for one screen. They can be added when state is shared.
- **Design choice:** Each question is a heading with its answer below, so a chat reads like study notes.

## Step 5: Test
| Check | Result |
|---|---|
| Backend tests | 25 passed |
| Frontend lint and production build | Passed |
| Real streamed reply that used an earlier message | Worked; the first text took about 8 seconds in that one call |
| Browser test with a fake server | Ask, stop, retry, errors, new chat and a 360-pixel phone width all worked |

| Problem | Cause | Fix |
|---|---|---|
| The question box had two outlines | A general focus style overrode the box's own style | Moved the general style to Tailwind's base layer |

## Step 6: Improve the UX and UI
- **What:** Ismail asked for a better design, so Claude rebuilt the screen.

| Change | Why |
|---|---|
| Sidebar with saved chats | People can return to earlier answers, and a refresh no longer loses them |
| Replies continue while another chat is open | Nobody has to wait on one screen |
| Delete with Undo | A mistake is easy to reverse, without a confirmation box every time |
| Question box in the middle of the start screen, with four examples | The first action is obvious, and the examples show what the app can do |
| Copy buttons for answers and code | Copying is a common next step |
| Coloured code with its language shown | Code is easier to read |
| Dark mode | Comfortable at night |
| "Latest" button | Reading earlier text is not interrupted by a new reply |
| Slide-out menu on phones | Friends will probably open the app on a phone |

- **Main code decision:** Chats moved out of React into `chat-store.ts`, and components read it with `useSyncExternalStore`. This lets a reply continue when its chat is not on screen.
- **Why browser storage:** It needs no database or login. The trade-off is that chats stay in one browser and can be lost if its data is cleared.
- **New packages:** `lucide-react` for icons and `rehype-highlight` for code colours.
- **Check:** Lint and build passed. A browser test with a fake server covered saving, switching during a reply, copy, stop, retry, undo, dark mode and a 360-pixel phone width.

## Step 7: Use the Axion colours
- **What:** Ismail asked for the Axion theme colours. Blue and yellow were replaced with neutral black, white and grey, and dark mode is now the default.
- **Why it was a small change:** Colours are named by their job, such as `paper`, `ink` and `primary`, in `app/globals.css`. Most components did not need new logic, only new names.
- **Rule from the theme:** Colour is used only where it means something, such as errors, links and code.
- **What stayed the same:** Layout and fonts. No Axion logo or name is used, because Cognio AI is a separate personal project.
- **Check:** Lint, build and the same browser test passed in dark and light mode.

## Known limits
- Chats are saved in one browser only, up to 50. They do not move between devices.
- Gemini sends text in groups of words, so it appears in chunks and not letter by letter.
- There is no login or usage limit yet, so it is not ready to share.
- There are no automated frontend tests in the repo yet.

## What I did and learned (Ismail)

