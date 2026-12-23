# Theory Notes 06: Embeddings and RAG

## 1. Definitions
- **Embedding:** a list of numbers that represents the meaning of a text.
- **RAG (retrieval-augmented generation):** finding relevant text first, then giving it to an LLM to answer from.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| Vector | A list of numbers. Similar meanings give vectors that point in similar directions |
| Cosine similarity | Compares the direction of two vectors. 1 means the same direction |
| Chunk | A small piece of a document |
| Overlap | Text repeated between neighbouring chunks |
| Top-k | How many of the closest chunks are used |
| Grounding | Basing an answer on supplied text |

## 3. Internal working
**When a document is added**
1. Read the text.
2. Split it into chunks.
3. Turn each chunk into a vector.
4. Store the text, page and vector.

**When a question is asked**
1. Turn the question into a vector with the same model.
2. Find the closest chunks.
3. Add them to the prompt with numbers.
4. The model answers and cites the numbers.

## 4. Terminology
- **Vector database:** stores vectors and finds the closest ones. pgvector adds this to PostgreSQL.
- **Exact search:** compares every vector. Always finds the closest, but slows down as data grows.
- **HNSW:** an index for approximate search. Much faster on large data, but it can miss some results.
- **Indirect prompt injection:** instructions hidden in a document that try to control the AI.

## 5. Architecture
    Document -> read -> split -> embed -> pgvector
                                             |
    Question -> embed -> find closest chunks-+-> prompt -> Gemini -> answer with sources

## 6. Practical examples
- `uv run python -m scripts.compare_meaning`: compares the meaning of sentences you choose.
- `apps/api/app/documents/reader.py`: splitting with overlap.
- `apps/api/app/documents/prompt.py`: grounding and citation rules.

## 7. Advantages and limitations
- Answers can use private or new information without training a model.
- Readers can check the source.
- If the right chunk is not found, the answer will be wrong or missing.
- Chunks lose their surroundings, and tables often split badly.
- RAG reduces hallucination but does not stop it.

## 8. Real-world applications
Company knowledge assistants, customer support, policy search, and research tools.

## 9. Interview questions
1. **RAG or fine-tuning?** RAG supplies facts that can change. Fine-tuning changes behaviour, style or format. They can be combined.
2. **Why split documents?** One vector for a long document mixes many topics, so nothing matches well.
3. **How do you choose a chunk size?** Small chunks are precise but lack context. Large ones have context but are vague. Test with real questions.
4. **Why must questions and documents use the same embedding model?** Vectors from different models cannot be compared.
5. **When do you need a vector index?** When checking every vector becomes too slow. Small collections do not need one.
6. **An answer is wrong. How do you debug it?** First see whether the right chunk was found. If not, fix retrieval. If it was, fix the prompt or model.
7. **How do you keep users' data separate?** Filter by owner in every database query, not in the prompt.

## 10. Key takeaways
- RAG quality depends first on finding the right text.
- Search by meaning is not search by words.
- Make the model cite sources and allow it to say "I couldn't find it".
- Treat documents as untrusted input.
