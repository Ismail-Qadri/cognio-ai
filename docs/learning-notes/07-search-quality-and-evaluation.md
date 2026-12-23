# Theory Notes 07: Search Quality and Evaluation

## 1. Definitions
- **Hybrid search:** combining search by meaning with search by words.
- **Reranking:** using a slower, more accurate model to reorder the first results.
- **Evaluation:** measuring quality with fixed questions and known answers.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| Dense search | Search by meaning, using embeddings |
| Sparse search | Search by words, such as BM25 |
| BM25 | Scores matching words, with more weight for rare words and less for long texts |
| Reciprocal rank fusion (RRF) | Joins rankings by place: each result earns `1 / (60 + place)` from each list |
| Hit rate at k | How often a correct result is in the first k |
| MRR | Average of `1 / place` for the first correct result. 1.0 means always first |
| Held-out set | Questions kept aside to confirm a decision |

## 3. Internal working
1. Search by meaning and by words.
2. Combine the two rankings.
3. Optionally rerank the best candidates.
4. Give the top results to the model.

## 4. Terminology
- **Overfitting:** changes that fit your test questions but not new ones.
- **Baseline:** the simple method that new ideas must beat.
- **Cross-encoder:** a reranking model that reads the question and text together.
- **Regression:** something that worked before and is now worse.

## 5. Workflow
    Baseline -> idea -> measure -> keep or drop -> confirm on held-out questions -> ship

## 6. Practical examples
- `uv run python -m evaluation.search_quality`: compares the methods.
- `apps/api/app/documents/ranking.py`: BM25, fusion and reserved places.
- `datasets/evaluation/questions.json`: questions and expected text.

## 7. Advantages and limitations
- Word search finds exact codes and names that embeddings can miss.
- Word search misses synonyms, so weak matches can hurt when it has equal weight.
- Reranking improves order but costs time and money.
- A small test set can only show large differences reliably.

## 8. Real-world applications
Support search, legal and medical search, shops, and company knowledge assistants.

## 9. Interview questions
1. **When does search by meaning fail?** With exact codes, names and numbers, because similar-looking ones have similar vectors.
2. **Why does RRF use places and not scores?** The searches use different score scales that cannot be added fairly.
3. **Is hybrid search always better?** No. In our test, equal fusion lowered hit rate at 6 from 96% to 89%. Measure on your own data.
4. **How do you evaluate RAG?** Measure retrieval and answers separately, so you know which part to fix.
5. **Why keep a held-out set?** To check that an improvement works on questions you did not tune for.
6. **When is reranking worth it?** When order matters, there are many candidates, or you can send only a few pieces.
7. **Tell me about a decision you made with data.** We dropped equal fusion and reranking, and kept a cheaper method that found the right text every time in our test.

## 10. Key takeaways
- Measure before you ship.
- A popular method is a starting point, not an answer.
- Better numbers must be worth their cost.
- Say how small your test was.
