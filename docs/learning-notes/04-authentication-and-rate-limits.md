# Theory Notes 04: Authentication and Rate Limits

## 1. Definitions
- **Authentication:** proving who someone is.
- **Authorization:** deciding what they may do.
- **Rate limit:** the most someone may use in a period.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| OpenID Connect | A standard for signing in through another service, built on OAuth 2.0 |
| ID token | A signed statement from Google about who signed in |
| JWT | A token with a header, claims and a signature. Anyone can read it, but changes break the signature |
| Claim | One fact in a token, such as `email` or `exp` |
| Session | What keeps someone signed in between requests |

## 3. Internal working
1. Google signs in the person and gives the browser an ID token.
2. The browser sends it to our backend.
3. The backend checks it with Google's public key.
4. The backend checks the invited list and sets its own session cookie.
5. The browser sends the cookie with every request.
6. Each chat message is counted before the model is called.

## 4. Terminology
- **RS256:** a private key signs and a public key checks. Google uses this.
- **HS256:** one shared secret signs and checks. Our session uses this.
- **CSRF:** another site makes a browser send an unwanted request.
- **XSS:** an attacker's script runs inside your page.
- **Race condition:** the result depends on which of two actions finishes first.

## 5. Workflow
    Google -> ID token -> backend checks -> session cookie -> chat -> count message -> Gemini

## 6. Practical examples
- `apps/api/app/auth/tokens.py`: checks and creates tokens.
- `apps/api/app/usage/limiter.py`: counts messages safely.
- `apps/api/tests/test_auth.py`: tries fake and expired tokens.

## 7. Advantages and limitations
- We never handle passwords, but sign-in depends on Google.
- Signed sessions need no database lookup, but they are hard to cancel early.
- A daily limit is fair and simple, but it does not stop many messages in one minute.

## 8. Real-world applications
Paid API plans, company single sign-on, and free tiers of AI products.

## 9. Interview questions
1. **Authentication or authorization?** Authentication is who you are. Authorization is what you may do.
2. **Is a JWT encrypted?** Usually not. It is signed, so never put secrets in it.
3. **Why check `aud`?** To reject tokens made for another app.
4. **Why use an HttpOnly cookie instead of localStorage?** Injected scripts cannot read it.
5. **Why count usage in one SQL statement?** To prevent a race condition.
6. **Why do AI apps need limits?** Each call uses money or quota, so one user can affect everyone.

## 10. Key takeaways
- Never trust the browser. Check everything on the server.
- Signing in does not mean someone is allowed in.
- Check and count in one step.
