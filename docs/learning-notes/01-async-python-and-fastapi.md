# Theory Notes 01: Async Python and FastAPI

## 1. Definitions
- **FastAPI**: a Python web framework that uses type hints to validate requests, shape responses and generate API documentation.
- **Async programming**: a way for one thread to make progress on many tasks by switching while they wait for I/O.

## 2. Core concepts
| Concept | Meaning | Closest thing in JavaScript |
|---|---|---|
| Coroutine | What calling an `async def` function returns; it does not run until awaited or scheduled | A Promise, except a Promise starts immediately |
| `await` | Pause here and let the event loop run something else | `await` |
| `asyncio.gather` | Run several awaitables concurrently | `Promise.all` |
| Pydantic model | A typed class that validates data at runtime | A Zod schema |
| Dependency injection | FastAPI calls a function and passes you its result | Similar in spirit to React Context |

## 3. Internal working of one request
1. **Uvicorn** (the ASGI server) accepts the connection and parses the HTTP request.
2. It calls the FastAPI app through **ASGI**, the standard interface between async servers and apps.
3. The router matches the path and method.
4. FastAPI resolves dependencies and validates inputs. Invalid input returns 422 before your code runs.
5. `async def` handlers run on the event loop; plain `def` handlers run in a thread pool.
6. The result is validated against the return type, converted to JSON and sent.

## 4. Terminology
- **Concurrency**: many tasks in progress. **Parallelism**: many tasks executing at the same instant.
- **I/O-bound**: mostly waiting (LLM APIs, databases). **CPU-bound**: mostly computing (parsing, local embeddings).
- **GIL**: in standard CPython, allows only one thread to execute Python bytecode at a time.

## 5. Workflow
    Client -> Uvicorn -> FastAPI router -> dependencies + validation -> handler -> response model -> JSON

## 6. Practical examples
- `experiments/async/blocking_vs_async.py`: sequential, concurrent and accidentally blocking calls.
- `apps/api/app/api/health.py`: router, response model and injected settings.

## 7. Advantages and limitations
- One process can hold many slow LLM calls open cheaply.
- Types give validation and docs from one definition.
- One blocking call in an `async def` handler freezes every request in that process.
- Async does not speed up CPU-bound work; use a thread pool, process pool or job queue.

## 8. Real-world applications
Streaming chat, calling several models at once, agents running tools concurrently, RAG services.

## 9. Interview questions
1. Why does async suit LLM applications?
2. What happens if you call `time.sleep(5)` in an `async def` endpoint? In a `def` endpoint?
3. What is the difference between concurrency and parallelism?
4. What is ASGI, and how does it differ from WSGI?
5. Why inject settings with `Depends` rather than importing a global?

## 10. Key takeaways
- LLM apps mostly wait, so async fits them well.
- `async def` is a promise that you will not block.
- Validate at the boundary, so the inside of the app can trust its data.
