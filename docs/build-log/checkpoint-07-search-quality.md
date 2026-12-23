# Checkpoint 07: Better Search, with Proof

**Goal:** find the right text more often, and prove it with numbers.
**Status:** built and tested by Claude (needs pushing to go live)

## Step 1: Build a fair test
**Folder:** `datasets/evaluation`

- **What:** 18 real pages from the FastAPI documentation, split into 166 pieces, with 52 questions.
- **Two kinds of question:** everyday words, and exact technical names.
- **Why two sets:** 28 questions were used to try ideas. 24 were written afterwards and used to confirm the choice. Adjusting and judging on the same questions gives results that look better than they are.

## Step 2: Try the search methods
**Files:** `apps/api/app/documents/ranking.py`, `apps/api/evaluation/search_quality.py`

- **Meaning:** compares embeddings, as in Checkpoint 06.
- **Words:** BM25, where rare words count more than common ones.
- **Both, equally:** reciprocal rank fusion, the common textbook method.
- **4 meaning + 2 word:** mostly meaning, with two places kept for the best word matches.
- **Reranked by AI:** a model reads up to 20 pieces and orders them.

## Step 3: Results
How often a correct piece was in the 6 given to the AI, and how often it was first:

| Method | First set: top 6 | First set: first | Fresh set: top 6 | Fresh set: first |
|---|---|---|---|---|
| Meaning | 96% | 79% | 96% | 79% |
| Words | 75% | 54% | 75% | 62% |
| Both, equally | 89% | 71% | 88% | 67% |
| **4 meaning + 2 word** | **100%** | 79% | **100%** | 79% |
| Reranked by AI | 100% | 93% | 100% | 92% |

- **Surprise:** Combining both searches equally made results worse. Word search is weak on everyday questions and pushed good results out.

## Step 4: Decide
- **Chosen:** 4 meaning + 2 word. The right text always reached the AI, with no extra AI call.
- **Not used:** Reranking. It puts the answer first more often, but the AI reads all 6 pieces anyway. It adds 2 to 3 seconds and a second AI call to every question.
- **When to reconsider:** If people have many more documents, or if fewer pieces must be sent.

## Step 5: Check real answers
| Question | Before | After |
|---|---|---|
| What uses port 9999? | Couldn't find it | Traefik, as a proxy (correct) |
| What does table=True mean? | Couldn't find it | It marks a table model (correct) |

- **Check:** 81 backend tests passed. Search took about 35 ms for 166 pieces on PostgreSQL.

## Limits of this test
- 52 questions is a small test. The improvement over meaning alone is one question in each set.
- Claude wrote the questions, and real users will ask different ones.
- All pages are English technical documentation. Other languages and document types may behave differently.
- It measures search, not the wording of the final answers.

## What I did and learned (Ismail)

