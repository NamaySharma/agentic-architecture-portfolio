# Concept card: Part 1 - MCP (Model Context Protocol)

**In one sentence:** MCP is a standard way for an AI app to find and use tools, documents and ready-made requests that a separate program offers, so each pair of apps does not need its own custom connection.

## Who is who

- **Host:** the app the person uses. Here, Claude Desktop. It shows the chat, and it asks you to approve actions.
- **Client:** the part of the host that talks to one server. Claude Desktop runs one client for each server it is connected to.
- **Server:** the program that does the work. Here, `part-1-mcp-server/server.py`. It offers tools, a resource and a prompt, and it reads and writes the data files.
- **Model:** Claude, the AI. It reads the list of what the server offers, chooses what to call, and writes the answer. It never opens the data files itself.

**Example: "Is Clara ready for her first day?"**
1. You type the question into Claude Desktop (the host).
2. The model sees the list of tools and chooses `find_hire("Clara")`, then `get_hire_status("H002")`.
3. The client sends each request to the server over stdio (a plain text channel between two programs on your computer).
4. The server reads the CSV files and works out the facts: 6 days past the due date, not ready, a possible duplicate.
5. The model writes the answer in plain words.

Who does what: you ask and approve; the model chooses and explains; the server calculates and refuses bad changes; the app shows the approval prompt.

## Tool, resource or prompt?

| Kind | What it is | Can it change things? | Brightline example |
|---|---|---|---|
| **Tool** | Something the model can do. | Yes, if it is written to. | `update_task_status` changes one task. `get_hire_status` only reads. |
| **Resource** | A document the app can read. | No. | `brightline://policy/onboarding`, the policy text. |
| **Prompt** | A ready-made request a person can pick from a menu. | No. It only asks the model to do something. | `/weekly-review`, which asks for the upcoming hires and the open issues. |

Short version: a tool is a verb (*do* or *look up*), a resource is a noun (*read this*), and a prompt is a question someone asked in advance.

## MCP or a plain API?

- **Plain API:** your code calls a specific web address, with fixed inputs and outputs. You write one integration per app.
- **MCP:** one server describes its own tools, and any MCP-aware app can use them. The model reads that description and decides when to call each tool.

Brightline example: a script could read the HR data through a plain API. But the coordinator wants to ask questions in a chat. MCP lets Claude Desktop use the same server without us building a chat app.

**The cost of MCP:** an extra layer, and a model in the loop. The same question can get a slightly different answer, so the facts have to be worked out in code (not by the model), and the write tools need clear limits.

## When not to use MCP

- **The steps are always the same.** A script or a fixed workflow (Part 2) is cheaper, faster and easier to test. Example: "every Monday, list the contracts not yet signed" needs no model at all.
- **Only one fixed app will ever call it.** A plain API is enough.
- **The model must never see the data.** MCP shares what a tool returns with the model. Keep private data out of the tools.
- **You need the same answer every time, with no judgement.** Put the rule in code, and call it from wherever you need it.
- **An action must never happen.** A tool can be called by the model, so a dangerous action is safest left out entirely. That is why Brightline has no tool that marks a contract as signed, and why `update_task_status` refuses contract tasks in code.

## One line to remember

Use MCP when a person asks questions in an AI app and the answers need live data or a few carefully limited actions.
