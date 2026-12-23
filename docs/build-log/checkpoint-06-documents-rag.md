# Checkpoint 06: Chat with Your Documents (RAG)

**Goal:** add a document, ask about it, and get an answer that shows its source.
**Status:** built and tested by Claude (Ismail still needs to try it live)

## Step 1: Measure before designing
- **What:** Tested the free embedding models with the real key.
- **Found:** Each piece of text counts separately, and the free limit is 100 pieces a minute.
- **Decision:** One document can have at most 50 pieces, about 25 full pages.

## Step 2: Read and split documents
**File:** `apps/api/app/documents/reader.py`

- **What:** Reads PDF, TXT and MD files, then splits the text into pieces of up to 1,500 characters.
- **Why split:** A small piece is about one idea, so it can be found precisely. It also keeps the prompt short.
- **Why overlap by 200 characters:** A sentence cut at the end of one piece is whole in the next.
- **Why split page by page:** Each piece remembers its page, so answers can cite it.

## Step 3: Turn text into vectors
**File:** `apps/api/app/ai/embeddings.py`

- **What:** Uses `gemini-embedding-2` with 768 numbers for each piece.
- **Why 768 and not the default 3,072:** It needs a quarter of the storage. It is one of the sizes Google recommends.
- **Test with real embeddings:** For "How much holiday do staff receive?"

| Text | Score |
|---|---|
| Employees get 24 days of paid leave each year. | 0.753 |
| Staff receive a new laptop on a public holiday. | 0.718 |
| The server restarts at midnight. | 0.567 |

- **Lesson:** The best match shares almost no words with the question. The scores are close, so ranking matters more than any fixed cut-off.

## Step 4: Store and search
**File:** `apps/api/app/documents/store.py`

- **What:** PostgreSQL with pgvector finds the 6 closest pieces. On the laptop, SQLite uses the same calculation in Python.
- **Why no index yet:** Each person has at most 500 pieces, so checking them all is fast and exact.
- **Why every query needs an email:** Nobody can list, search or delete another person's documents.

## Step 5: Answer with sources
**Files:** `apps/api/app/documents/prompt.py`, `apps/api/app/api/chat.py`

- **What:** The pieces are numbered and added to the question. The model must cite them, or say it could not find the answer.
- **Security:** Documents can hide instructions for the AI. The prompt marks them as reference material, and their text cannot close its own tag. This lowers the risk but does not remove it.
- **Follow-up questions:** The search also includes the previous question.

## Step 6: Build the screens
**Folders:** `apps/web/features/documents`, `apps/web/features/chat`

- A Documents page, a "Use my documents" switch, and cited sources that open to show the original text.
- Only sources that the answer cites are shown.

## Step 7: Test
| Check | Result |
|---|---|
| Backend tests | 69 passed |
| Browser test with a fake server | Upload, errors, asking, sources, delete and phone width worked |
| PostgreSQL vector search with live Gemini answers | 5 of 5 questions handled correctly |

The 5 live questions covered a direct question, a follow-up, a different wording, a second document and something not in the documents. The second document also contained a hidden instruction, which the model ignored. **Five questions are a first check, not proof of quality.** Checkpoint 07 will measure it properly.

| Problem | Cause | Fix |
|---|---|---|
| `'function' object is not subscriptable` | A method named `list` hid Python's `list` type | Renamed it to `all_for` |

## Known limits
- Scanned PDFs, images and complex tables are not supported.
- A citation shows what the model says it used. Readers should still check it.
- Search by meaning can miss exact codes and names. Checkpoint 07 adds keyword search.

## What I did and learned (Ismail)

