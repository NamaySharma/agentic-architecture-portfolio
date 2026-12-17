# Agentic Architecture Portfolio

I'm building an AI onboarding agent step by step, and writing down **every architecture decision and why I made it**.

The aim isn't only working code. It's knowing which option to choose, when, and what it costs: MCP or a plain API, a workflow or an agent, one agent or several, how much freedom to give it, and how to prove it works.

> Status: **in progress** (started December 2026). Results will appear here only once they come from real test runs.

## The problem
**Brightline** is a fictional 300-person logistics company in Paris. Every new hire needs a signed contract, equipment, accounts, a buddy and an induction day. One HR coordinator chases all of it by email. It takes about two weeks, and things get missed.

All data is fake. See [`data/`](data/).

## How the project is built
Each part adds one layer, and each one ends with a concept card, a decision entry and the trade-offs I tested.

| Part | Topic | What I build | Status |
|---|---|---|---|
| 0 | Discovery | Process map of today's onboarding, and where the time goes | Set up, not started |
| 1 | MCP | An HR MCP server so an AI app can read and update onboarding data | Folder created, empty |
| 2 | Workflow vs agent | The same job as a fixed n8n workflow and as an agent, compared on the same test requests | Not started |
| 3 | Harness | The same job in Claude Code with rules, a skill and a reviewer subagent | Not started |
| 4 | Multi-agent and A2A | An orchestrator plus specialist agents, one connected over A2A | Not started |
| 5 | Guardrails and evals | Human approval, traces, a test set with a score, cost per run | Not started |
| 6 | Platform fit | How the design maps onto an enterprise HR platform | Not started |
| 7 | Demo | A 5-minute demo, a reusable playbook and my final decision rules | Not started |

## The decisions I'm learning to make
Each starts as a draft rule. Once I've tested it, I rewrite it with my own evidence in [`decisions.md`](decisions.md).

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
- `data/`: fake Brightline data (employees, new hires, onboarding tasks, IT tickets) and the onboarding policy. See [`data/README.md`](data/README.md).
- `part-0-discovery/`: process map and time analysis (Part 0)
- `part-1-mcp-server/`: the HR MCP server (Part 1, not started)
- `concepts/`: one short concept card per part
- `decisions.md`: every decision, the options and what it cost
- `failure-log.md`: what broke, why, and the fix
- `CLAUDE.md`: the instructions Claude Code follows in this repo

## Tools
Python · MCP · Claude Desktop · Claude Code · n8n (self-hosted) · Mistral API · Git/GitHub

## How I work
Claude Code writes most of the code. I plan each step, make the decisions, and only keep code I can explain.
