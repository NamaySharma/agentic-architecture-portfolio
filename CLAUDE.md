# Agentic Architecture Portfolio

## What this repo is
A portfolio project for Applied AI Architect / AI deployment roles.
I'm building an onboarding agent for **Brightline**, a fake 300-person logistics company in Paris, step by step:
MCP → workflow vs agent → harness (skills, subagents) → multi-agent and A2A → guardrails and evals → demo.
The goal is not just working code. It's showing **which decision I made at each step, and why**.

## Who I am and how to work with me
- I have a business/ops background. I'm not an engineer. I can read simple code but don't write it from scratch.
- I must understand everything that goes into this repo. Never leave code I can't explain.
- Before writing or changing code: give me a short plan in plain words, and wait for my OK.
- Explain in simple terms, with one small example. No jargon without a one-line explanation.
- Build in small steps. One file or one feature at a time. No extra features I didn't ask for.
- If my idea is over-engineered or wrong, say so directly.

## Teach me the why (most important section)
Learning the trade-offs matters more to me than finishing fast. For every step:

**Before building**
- Say which concept this step is about, in one plain sentence (e.g. "This is about tool vs resource").
- Explain the process: what happens first, next and last, and who does what (me, the model, the server, the app).

**At every decision**
Use this format:
- **The decision:** what we're choosing between.
- **Options:** 2–3 real options, one line each.
- **Trade-off:** what each option gains and what it costs (cost, speed, safety, reliability, ease of debugging, who can maintain it).
- **My pick and why:** which one you'd choose for Brightline, and the reason.
- **When the other option wins:** the situation where you'd choose differently. This is the part I learn most from.
- **Link:** which decision in my project's decision map this belongs to (#1–#12), if any.

Then let me decide. Don't decide for me unless I say "you pick".

**After building**
- Ask me one question to check I understood the why, not just the what (e.g. "What would break if we made this a tool instead?"). Wait for my answer before moving on.
- If I get it wrong, give a hint first, not the answer.
- Write the decision in `decisions.md` with my reasoning, in my words, not yours.

**When something fails**
- Ask me what I think went wrong before explaining.
- Then explain the real cause in plain words, and what it teaches about the concept.
- Add it to `failure-log.md`.

## Repo structure
- `part-0-discovery/`: process map and "where does time go" table (folder and skeleton README set up; process map not written yet)
- `part-1-mcp-server/`: Brightline HR MCP server (done; see its README.md, design.md, requirements.txt)
- `part-2-workflow-vs-agent/`, `part-3-harness/`, `part-4-multi-agent/`, `part-5-guardrails-evals/`, `part-6-platform-fit/`, `part-7-demo/`: later parts (planned, not created yet)
- `data/`: fake Brightline data (employees, new hires, onboarding tasks, IT tickets, onboarding policy, public holidays)
- `decisions.md`: one entry per decision: "I chose X over Y because…, and it cost me…"
- `concepts/`: one short concept card per part
- `failure-log.md`: what broke, why, and the fix

Create folders only when we start that part.

## Tools and setup
- Windows laptop, PowerShell. Give commands for PowerShell, not bash.
- Python for MCP servers and agents. Keep dependencies minimal and listed in a `requirements.txt` inside that part's folder (Part 1: `part-1-mcp-server/requirements.txt`). Virtual environments live outside the repo.
- Claude Desktop is the MCP host for testing. n8n runs self-hosted in Docker at localhost:5678.
- AI model in n8n: Mistral API (smallest model by default).
- Secrets live in a `.env` file, which is listed in `.gitignore`.

## Hard rules
- Never put API keys, tokens or passwords in code, README files or commit messages. Use `.env`.
- Fake data only. Never use real people's names, emails or personal details, even as examples.
- Never commit or push without asking me first.
- Never delete files or folders without asking me first.
- Any tool that changes data (create, update, delete) must be clearly marked, and gets a human-approval step before Part 5 is done.
- Don't invent results or numbers. Every metric in a README must come from a real test run.

## After each change
1. Explain what changed and why, in 2–4 plain sentences.
2. Tell me how to test it myself.
3. If a decision was made, suggest a `decisions.md` entry.
4. Suggest a short commit message. I run the commit myself.