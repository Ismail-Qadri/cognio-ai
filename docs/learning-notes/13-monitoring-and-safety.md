# Theory Notes 13: Monitoring and AI Safety

## 1. Definitions
- **Observability:** being able to see from outside what happens inside a system.
- **Prompt injection:** text that tricks an AI into following someone else's orders.

## 2. Core concepts
| Attack | Where the order is |
|---|---|
| Direct injection | In the user's own message |
| Indirect injection | Hidden in a document, web page or tool result |

**The dangerous combination:** private data, untrusted text and a way to send data out. Remove one of the three and most leaks become impossible.

## 3. Internal working
1. A model receives instructions and data as one text, so it can confuse them.
2. Rules in the prompt make this less likely, but never impossible.
3. Limits in code work even when the model is fooled.

## 4. Terminology
- **Red teaming:** attacking your own system to find weak spots.
- **Data exfiltration:** secretly sending data out.
- **CSP (Content Security Policy):** a rule that tells the browser what it may load.
- **p50 and p95:** half, or 95 of 100, answers are faster than this.
- **Token:** the small piece of text that AI models count and charge for.

## 5. Workflow
    untrusted text -> rules in the prompt -> few tools -> human approval -> safe display
                         (can fail)          (code)        (person)          (code)

## 6. Practical examples
- `evaluation/attacks.py`: six attacks.
- `components/markdown.tsx`: safe images and links.
- `app/activity/store.py`: records without private text.

## 7. Advantages and limitations
- Several walls are safer than one perfect wall.
- Monitoring shows slow or failing parts, but not whether an answer was true.
- Storing full questions helps debugging, but it is a privacy risk.

## 8. Real-world applications
Email assistants, customer support, coding agents and any AI that reads text from strangers.

## 9. Interview questions
1. **What is indirect prompt injection?** Harmful orders hidden in data that the AI reads, such as a document.
2. **Can a better prompt solve it?** No. It lowers the risk. Limits in code are still needed.
3. **How can an image leak data?** The browser loads its address by itself, and the address can contain private text.
4. **How did you protect your app?** Clear rules, few tools, approval for changes, no images in answers, and a CSP.
5. **Why use p95 and not only the average?** An average hides the slow answers that annoy people.
6. **What do you monitor in an AI app?** Time, tokens, errors, tool failures and quality checks.
7. **What should you not log?** Private text and keys. Log how it went, not what was said.

## 10. Key takeaways
- Assume that the model can be fooled, and limit what happens then.
- Attack your own app before someone else does.
- Measure without collecting private text.
