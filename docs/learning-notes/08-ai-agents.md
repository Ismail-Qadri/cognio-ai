# Theory Notes 08: AI Agents

## 1. Definitions
- **AI agent:** a program where a language model decides the next step in a loop, using tools, until the task is done.
- **Tool calling:** the model asks for a function to be run. Our code runs it, not the model.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| Agent loop | Model decides, tool runs, model sees the result, repeat |
| ReAct | "Reason and act": mixing thinking with tool use |
| Tool schema | The name, description and inputs that the model sees |
| Observation | A tool result given back to the model |
| Guardrail | A rule in code that limits what the agent can do |
| Stopping condition | What ends the loop |

## 3. Internal working
1. Send the question, instructions and list of tools.
2. The model answers, or asks for one or more tools.
3. Code checks the input and runs the tools.
4. The results are added to the history.
5. Go back to step 2, until there is an answer or a limit is reached.

## 4. Terminology
- **Workflow:** the steps are fixed in code.
- **Agent:** the model chooses the steps.
- **Parallel tool calls:** several independent tools at the same time.
- **Trajectory:** the full list of steps an agent took.
- **Least privilege:** give only the access that is needed.

## 5. Workflow
    Question -> model -> needs a tool? -- no --> answer
                  ^            |
                  |           yes
                  |            v
               result <- check input <- run tool

## 6. Practical examples
- `apps/api/app/agents/loop.py` in commit `06c3784`: the whole loop. Checkpoint 09 replaced it with `graph.py`.
- `apps/api/app/agents/tools.py`: what a tool is.
- `apps/api/tests/test_agent.py`: agents that loop forever, crash or misuse tools.

## 7. Advantages and limitations
- Agents handle questions whose steps are not known in advance.
- They are slower, cost more and are harder to predict than one model call.
- Mistakes can add up: if each of 5 steps is right 95% of the time, all 5 are right about 77% of the time.
- If the steps are always the same, a fixed workflow is usually better.

## 8. Real-world applications
Coding assistants, research, customer support, data analysis and IT operations.

## 9. Interview questions
1. **Agent or workflow?** In a workflow, code fixes the steps. In an agent, the model chooses them.
2. **Does the model run the tools?** No. It only sends a request. Our code decides whether to run it.
3. **How do you stop an endless loop?** Limit turns and time, block repeated requests, and remove the tools on the last turn.
4. **How should tool errors be handled?** Return a short, useful message to the model, and log the private details.
5. **Why check tool inputs?** The model writes them, so they can be wrong or influenced by hidden instructions.
6. **How do you secure an agent?** Least privilege, checks in code, identity from the session, and approval before important actions.
7. **How do you evaluate an agent?** Check the final answer, the chosen tools, their inputs, the number of steps, time and cost.
8. **Tell me about an agent bug you found.** When a tool failed, the model filled the gap with a guess and calculated with it. We allowed one retry, told it to report missing data, and tested by breaking the tool on purpose.
9. **Why is search weak at "how many" questions?** It returns only the closest pieces, so items can be missing. Read the whole document when it fits, or use structured data.
10. **When do you need a framework?** When you need saved state, branching, approvals or recovery that would be hard to maintain by hand.

## 10. Key takeaways
- An agent is a loop with a model, tools and limits.
- The model suggests, and the code decides.
- Clear tool descriptions and error messages improve the agent.
- Start with tools that only read.
