# Agentic Architecture Portfolio

I'm building an AI onboarding agent for a fictional company, step by step, and writing down **every architecture decision and why I made it**.

The aim isn't only working code. It's knowing which option to choose, when, and what it costs: MCP or a plain API, a workflow or an agent, one agent or several, how much freedom to give it, and how to prove it works.

> **Status:** Part 1 (MCP server) is **done**. Part 0 is set up with a skeleton. Parts 2 to 7 are **planned**. Results appear here only once they come from real test runs.

## The problem

**Brightline** is a fictional 300-person logistics company in Paris. Every new hire needs a signed contract, equipment, accounts, a buddy and an induction day. One HR coordinator chases all of it by email. It takes about two weeks, and things get missed.

All data is fake, and all names are invented. See [`data/`](data/).

## What Part 1 does, in plain words

The HR coordinator can ask Claude Desktop questions such as "Is Clara ready for her first day?" or "What's open with IT right now?". Claude answers by calling a small program I wrote, the **Brightline HR MCP server**. That program reads the onboarding data, works out the facts (what is overdue, who is ready, what a missing manager blocks), and returns them. It can also make a few careful changes, such as updating a task's status or raising an IT request. It can never delete a record, change a start date, mark a contract as signed, or contact a candidate.

Full details: [`part-1-mcp-server/README.md`](part-1-mcp-server/README.md).

```mermaid
flowchart LR
    C[HR coordinator] -->|asks a question| CD[Claude Desktop<br/>host and MCP client]
    CD -->|tool calls over stdio| S[Brightline MCP server<br/>part-1-mcp-server/server.py]
    S -->|reads and checks| D[(data/ CSV files<br/>and policy document)]
    S -->|answers with facts| CD
    CD -->|answer in plain words| C
```

## How the project is built

Each part adds one layer. Each one ends with a concept card, decision entries, and the trade-offs I tested.

| Part | Topic | What it does | Status |
|---|---|---|---|
| 0 | Discovery | Process map of today's onboarding, and where the time goes | Set up (skeleton only) |
| 1 | MCP | An HR MCP server so an AI app can read and update onboarding data | **Done** |
| 2 | Workflow vs agent | The same job as a fixed n8n workflow and as an agent, compared on the same test requests | Planned |
| 3 | Harness | The same job in Claude Code with rules, a skill and a reviewer subagent | Planned |
| 4 | Multi-agent and A2A | An orchestrator plus specialist agents, one connected over A2A | Planned |
| 5 | Guardrails and evals | Human approval, traces, a test set with a score, cost per run | Planned |
| 6 | Platform fit | How the design maps onto an enterprise HR platform | Planned |
| 7 | Demo | A 5-minute demo, a reusable playbook and my final decision rules | Planned |

## The decisions I'm learning to make

Each one starts as a draft rule. Once I've tested it, I rewrite it with my own evidence in [`decisions.md`](decisions.md).

1. Does this step need AI at all?
2. Workflow or agent?
3. Plain API, MCP or A2A?
4. Tool, resource or prompt?
5. A few broad tools or many narrow ones?
6. Read or write? Local or remote? What permissions?
7. Which model?
8. What goes into the model's context?
9. Which harness?
10. One agent or several?
11. How much freedom does the agent get?
12. How do I know it works?

## Repo map

- `part-1-mcp-server/`: the HR MCP server, its design, tests and README. **Start here.**
- `part-0-discovery/`: process map and time analysis (skeleton, planned)
- `data/`: fake Brightline data (employees, new hires, onboarding tasks, IT tickets), the onboarding policy and the public holidays list. See [`data/README.md`](data/README.md).
- `concepts/`: one short concept card per part. [`part-1-mcp.md`](concepts/part-1-mcp.md) covers MCP.
- `decisions.md`: every decision, the options and what it cost
- `failure-log.md`: what broke, why, and the fix
- `CLAUDE.md`: the instructions Claude Code follows in this repo

## Tools

Python · MCP (Python SDK version 1) · Claude Desktop · Claude Code · n8n (self-hosted, planned) · Mistral API (planned) · Git/GitHub

## How I work

Claude Code writes most of the code. I plan each step, make the decisions, and only keep code I can explain.
