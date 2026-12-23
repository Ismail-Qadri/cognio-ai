# Theory Notes 09: LangGraph and Human Approval

## 1. Definitions
- **LangGraph:** a framework that describes an agent as a graph of steps with shared, saved state.
- **Human in the loop:** a person checks or decides before the agent continues.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| State | The data that passes between steps |
| Node | A function that reads the state and returns changes |
| Edge | What runs next. A conditional edge chooses |
| Reducer | How a change is combined with old state, such as adding to a list |
| Checkpointer | Saves the state, so a run can continue later |
| Thread | One saved run, found by its ID |
| Interrupt | Pauses the graph and waits for a value |

## 3. Internal working
1. The graph runs a node and combines its changes with the state.
2. An edge chooses the next node.
3. `interrupt()` stops the run, and the checkpointer saves the state.
4. Later, `Command(resume=...)` loads the state and runs that node again from the start.
5. This time `interrupt()` returns the answer, and the run continues.

## 4. Terminology
- **Durable execution:** work that survives restarts.
- **Idempotent:** doing it twice has the same effect as doing it once.
- **Side effect:** a change outside the function, such as saving or sending.
- **Atomic:** happens completely in one step, or not at all.

## 5. Workflow
    ask_model -> needs a tool? -- no --> end
        ^            |
        |            +-- changes something --> ask_for_approval (pause) --+
        |            |                                                    |
        |            +-- only reads ---------> use_tools <----------------+
        +-------------------------------------------+

## 6. Practical examples
- `apps/api/app/agents/graph.py`: the whole graph.
- `apps/api/app/agents/runs.py`: taking a run only once.
- `apps/api/tests/test_approval.py`: restarts, double clicks and other people's runs.

## 7. Advantages and limitations
- Pausing, saving and branching are ready to use and easy to see.
- The framework adds dependencies, start-up time and its own rules to learn.
- It does not add permissions, limits or protection against double approval. You still write those.
- For a short, read-only agent, a simple loop is enough.

## 8. Real-world applications
Sending emails, refunds, publishing content, changing databases and deploying software.

## 9. Interview questions
1. **What does LangGraph add to a simple loop?** Saved state, pausing and resuming, clear branching and streaming.
2. **What is a checkpointer?** It saves the state under a thread ID, so a run can continue after a pause or restart.
3. **What happens to a node when a run resumes?** It starts again from its first line, so put side effects after the interrupt or in another node.
4. **Which actions need approval?** Those that change data, cost money, contact people or are hard to undo.
5. **How do you stop a double approval?** Change the status from paused to running in one database statement, and continue only if it succeeded.
6. **Why show the full action before approval?** People can only catch mistakes they can see.
7. **What goes in state, and what stays out?** Plain data that is needed later goes in. Connections, secrets and functions stay out.
8. **Is approval enough for safety?** No. People click quickly, so also use limits, permissions and checks in code.

## 10. Key takeaways
- A graph is the agent loop with named steps and saved state.
- Ask before changing, not after.
- Assume that any step can run twice.
- The framework handles the flow. You still handle the safety.
