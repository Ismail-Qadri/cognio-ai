# Theory Notes 05: Deployment

## 1. Definition
**Deployment** means running an app on servers that other people can reach.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| Environment variable | A setting given to the app from outside the code |
| Infrastructure as code | Describing servers and services in files kept in Git |
| Stateless service | A server that keeps no important data on itself, so it can be replaced |
| Health check | An address the host calls to see whether the app works |
| Cold start | The delay while a sleeping service starts |
| Reverse proxy | A server that passes requests to another server |
| Continuous deployment | A new version goes online after each push |

## 3. Internal working
1. A push to GitHub tells Render and Vercel that the code changed.
2. Each one installs the locked packages and builds its part.
3. Render checks the health address before sending visitors to the new version.
4. The browser opens the website on Vercel.
5. Vercel passes `/api` calls to Render, which uses Neon and Gemini.

## 4. Terminology
- **Origin:** the scheme, host and port of a site.
- **Connection pool:** open database connections that are reused.
- **Serverless database:** one that sleeps when idle and wakes when needed.

## 5. Architecture
    Browser -> Vercel (website) -> Render (FastAPI) -> Neon (PostgreSQL)
                                                    -> Gemini API

## 6. Practical examples
- `render.yaml`: describes the backend.
- `apps/web/next.config.ts`: passes `/api` to the backend.
- `apps/api/app/core/config.py`: reads settings from the environment.

## 7. Advantages and limitations
- Managed hosting removes most server work, but free plans sleep and have limits.
- Same code everywhere, with different settings, reduces surprises.
- Deploying on every push is quick, but a broken push also goes online unless tests run first.

## 8. Real-world applications
Portfolio projects, demos and small company tools. Larger systems add test environments, scaling and alerts.

## 9. Interview questions
1. **Why keep settings outside the code?** The same code runs everywhere, and secrets stay out of Git.
2. **Why not use SQLite on this host?** Its local files disappear when the service restarts.
3. **What is a cold start, and how can you reduce its effect?** It is the start-up delay. Keep a server running, or explain the wait to users.
4. **Why have a health check?** The host can avoid sending visitors to a broken version.
5. **Why send API calls through the website?** The browser sees one site, so the login cookie is not blocked.

## 10. Key takeaways
- Keep servers replaceable and data in a database.
- Never put secrets in Git.
- Test with the same type of database you use online.
