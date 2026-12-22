# Theory Notes 02: LLM Fundamentals and Model Gateways

## 1. Definition
A **large language model (LLM)** is a neural network trained to predict the next token in a sequence. Chat replies are produced by repeating that prediction.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| Token | A piece of text, such as a word or part of a word. Limits and prices are counted in tokens |
| Context window | The most tokens a model can consider in one call |
| System instruction | Rules from the developer, kept separate from the user's message |
| Temperature | How much randomness is used when choosing tokens. Some newer models ignore custom values |
| Thinking | Extra reasoning before the answer. It can improve hard answers but takes longer |
| Hallucination | A confident answer that is wrong or invented |

## 3. Internal working
1. The text is split into tokens, and each token becomes a number.
2. Each number becomes a vector that represents meaning and position.
3. Transformer layers use **attention** to work out which tokens matter to each other.
4. The model gives every possible next token a probability.
5. One token is chosen and added to the text, and the process repeats until the reply ends.

## 4. Terminology
- **Inference:** running a trained model to get output.
- **Stateless:** the model does not remember earlier calls. Chat apps send the history again.
- **Rate limit:** how many requests or tokens are allowed in a period.
- **Model gateway:** one internal layer that all model calls go through.

## 5. Architecture in Cognio AI
    Browser -> POST /api/v1/chat -> validation -> ModelGateway -> GeminiGateway -> Gemini API
                                                       |
                                                       +-> another provider later

## 6. Practical examples
- `apps/api/app/ai/gateway.py`: the interface.
- `apps/api/app/ai/gemini.py`: one provider.
- `apps/api/tests/test_chat.py`: a fake provider used in tests.

## 7. Advantages and limitations
- LLMs handle many language tasks without separate training for each.
- They can be wrong, slow or unavailable, and the same prompt can give different replies.
- They do not know private or recent information unless you provide it. RAG addresses this.
- A gateway makes providers replaceable, but it can hide features that only one provider has.

## 8. Real-world applications
Chat assistants, summarising, extracting data, coding help, and agents.

## 9. Interview questions
1. **What is a token, and why does it matter?** It is the unit a model reads and writes. It decides cost, speed and what fits in the context window.
2. **How does a chatbot remember a conversation?** The app sends earlier messages again with each call.
3. **Why use a model gateway?** To keep provider code in one place, with shared error handling and tracking, and to make testing easier.
4. **Why should tests not call the real model?** Real calls are slow, use quota and give varying replies.
5. **Why hide provider errors from users?** They can expose internal details, and users need a clear action instead.

## 10. Key takeaways
- An LLM predicts tokens; it does not look up facts.
- The model has no memory between calls.
- Keep the key on the server, never in the browser or Git.
- Expect model calls to fail, and plan for it.
