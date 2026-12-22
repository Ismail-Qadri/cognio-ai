# Theory Notes 03: Streaming and Chat History

## 1. Definition
**Streaming** sends a reply in pieces while it is being produced. **Server-sent events (SSE)** is a simple text format for sending events from server to browser over HTTP.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| Time to first token | How long until the first text appears. It affects how fast an app feels |
| Async generator | A function that can `yield` many values over time and wait in between |
| Delta | One new piece of the reply |
| Chat history | Earlier messages, sent again with every call |
| CORS | Browser rules for reading replies from another origin |

## 3. Internal working
1. The browser sends the conversation with `fetch`.
2. FastAPI checks it, then starts a `StreamingResponse`.
3. The gateway reads Gemini's events and yields only the text.
4. FastAPI turns each piece into an SSE event and sends it.
5. The browser collects network chunks, splits them into events and updates the screen.

## 4. Event format
    event: delta
    data: {"text": "Hello"}

A blank line ends each event.

## 5. Architecture
    Chat screen -> chat-store.ts -> chat-api.ts -> /chat/stream -> ModelGateway -> Gemini
         ^                                                                       |
         +------------------------- delta events --------------------------------+

## 6. Practical examples
- `apps/api/app/api/chat.py`: `_events` turns the reply into SSE.
- `apps/web/lib/chat-api.ts`: reads events from the stream.

## 7. Advantages and limitations
- The app feels faster, although the total time is about the same.
- Users can stop a long reply early.
- Errors after the start cannot use a normal HTTP status.
- Some proxies hold data back, which hides the streaming effect.
- Long histories use more tokens, so old messages must be cut or summarised.

## 8. Real-world applications
Chat assistants, live logs, progress updates and agents that show each step.

## 9. Interview questions
1. **SSE or WebSockets for chat?** SSE suits one-way replies and is simpler. WebSockets suit two-way, real-time traffic such as voice.
2. **Why keep a buffer when reading a stream?** A network chunk can hold half an event or several events.
3. **How do you report an error after streaming has started?** Send it as an event, because the status code has already been sent.
4. **Does CORS protect an API?** No. It only limits browsers, so you still need authentication.
5. **What happens when a chat gets too long?** It costs more and can exceed the context window, so apps trim or summarise old messages.

6. **Why keep chat state outside React components?** A reply can continue when its screen is closed. `useSyncExternalStore` keeps the components in step with it.

## 10. Key takeaways
- Streaming improves how fast an app feels, not how fast the model works.
- The app, not the model, holds the conversation.
- Plan for failure before, during and after the stream.
