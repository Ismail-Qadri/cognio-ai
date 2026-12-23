# Theory Notes 11: Multi-Agent Systems and MCP

## 1. Definitions
- **Multi-agent system:** several AI agents, each with its own job, instructions and tools.
- **MCP (Model Context Protocol):** a standard way to connect AI apps to tools and data.

## 2. Core concepts
| Pattern | How it works |
|---|---|
| Writer and checker | One agent answers, another looks for mistakes. We use this |
| Supervisor | One agent gives work to specialists |
| Pipeline | Each agent passes its result to the next |
| Parallel | Several agents work at once, then the results are combined |

MCP has three parts: the **host** (the AI app), the **client** (one connection inside it) and the **server** (offers tools, resources and prompts).

## 3. Internal working
1. The client connects and asks which tools exist.
2. The model chooses a tool. The client sends the call.
3. The server runs it and returns the result.

## 4. Terminology
- **stdio:** the host starts the server as a program and talks to it directly. Used on one computer.
- **Streamable HTTP:** the server is on the internet.
- **Tool poisoning:** harmful orders hidden in a tool's description or result.

## 5. Workflow
    question -> agent -> tools -> answer -> checker -- no mistake --> done
                                    ^          |
                                    +- correct +

## 6. Practical examples
- `app/agents/checker.py`: the checking agent.
- `app/agents/docs_tool.py`: an MCP client.
- `app/mcp_server.py`: an MCP server.

## 7. Advantages and limitations
- A fresh view finds mistakes, and separate jobs keep instructions short.
- More agents mean more cost, more waiting and more places to fail.
- Start with one agent. Add another only when a test shows that it helps.

## 8. Real-world applications
Code review, research with fact checking, customer support, and AI apps that use company tools.

## 9. Interview questions
1. **When would you use several agents?** When jobs need different tools, permissions or a second opinion, and a test shows better results.
2. **Why does the checker get a clean page?** It doesn't see the first agent's reasoning, so it is less likely to repeat the same mistake.
3. **How did you measure your checker?** With planted mistakes and correct answers, counting both misses and false alarms.
4. **What problem does MCP solve?** Without it, every app needs its own connection to every tool. With it, each side builds one.
5. **Is MCP the same as function calling?** No. Function calling is how a model asks for a tool. MCP is how an app finds and reaches tools.
6. **What are the risks of an outside MCP server?** Its descriptions and results are untrusted. Allow only chosen tools, limit sizes and ask before changes.

## 10. Key takeaways
- Test whether an extra agent helps before you keep it.
- Remove code that a test shows to be useless.
- Treat outside tools as untrusted.
