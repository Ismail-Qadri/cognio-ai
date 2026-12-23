# Theory Notes 14: Automatic Checks and Presenting a Project

## 1. Definitions
- **CI (continuous integration):** every change is tested automatically.
- **CD (continuous deployment):** a change goes online automatically. Here, Render and Vercel do this.

## 2. Core concepts
| Kind of test | Example here | When it runs |
|---|---|---|
| Unit | Distance between two points | Every push |
| Integration | A question goes through the API to a fake model | Every push |
| Evaluation | Does the checking agent find planted mistakes? | By hand |

## 3. Internal working
1. A push starts the workflow.
2. GitHub prepares a clean computer and downloads the code.
3. It installs exactly the versions in the lock files.
4. It runs each step and stops at the first failure.

## 4. Terminology
- **Runner:** the computer that runs the workflow.
- **Lock file:** the exact version of every package, such as `uv.lock`.
- **Regression:** something that worked before and is now broken.
- **Supply chain attack:** harmful code hidden in a tool or package that you use.

## 5. Workflow
    push -> GitHub: style, tests, build -> green or red mark
         -> Render and Vercel: deploy at the same time

## 6. Practical examples
- `.github/workflows/checks.yml`: the workflow.
- `apps/api/tests/fakes.py`: stand-ins that keep tests free and offline.
- `apps/api/evaluation/`: tests for AI quality.

## 7. Advantages and limitations
- A clean computer finds "it works on my laptop" problems.
- Green tests don't prove that AI answers are good. That needs evaluation.
- Here, a failed check doesn't stop the deployment. It only warns.

## 8. Real-world applications
Almost every software team uses CI. AI teams also run evaluations before they change a model or a prompt.

## 9. Interview questions
1. **How do you test an AI app?** Normal tests with a fake model for the code, and fixed questions with the real model for quality.
2. **Why use a fake model?** It is free, fast and always gives the same answer.
3. **Why not run evaluations on every push?** They cost quota and vary. Run them when the model, the prompt or the search changes.
4. **Why fix actions to a commit?** A version name can be moved to new code, but a commit can't change.
5. **Why does the workflow have no keys?** Tests don't need them, so nothing can leak.
6. **What would you improve?** Test with PostgreSQL in CI, and deploy only after the checks pass.

## 10. Key takeaways
- Automate checks that always give the same answer.
- Measure AI quality separately, and share the limits as well as the results.
- A good README saves the reader time.
