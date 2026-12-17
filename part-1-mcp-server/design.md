# Part 1: Brightline HR MCP server design

## 1. Who uses it, and what will they ask?

User: the HR onboarding coordinator, and nobody else for now. No per-user permissions yet.

They need to know what's done, what's not, and who it's stuck on.

- Is Clara ready for her first day?
- What's still open for Sami, and who's holding it up?
- Who starts in the next two weeks and isn't ready?
- What's overdue, and on whom?
- What's open with IT right now?
- A hire withdrew. What do I need to cancel?

Key idea: many questions, few jobs. Tools are built for the jobs, not for each question.

## 2. What the server offers

### Read tools (safe, change nothing)

| Tool | Job | Answers |
|---|---|---|
| `find_hire(name)` | Turn a name into a hire ID; show all matches | Every question that uses a name |
| `get_hire_status(hire_id)` | Everything about one hire: tasks, tickets, what's late, who owns it | 1, 2, 6 |
| `list_upcoming_hires(days)` | Who starts soon, and whether they're ready | 3 |
| `list_open_issues(owner)` | Overdue tasks and open IT tickets, optionally for one owner | 4, 5 |

### Write tools (change data, need the coordinator's approval)

| Tool | What it does | Example |
|---|---|---|
| `update_task_status(task_id, new_status)` | Changes one task's status. Refuses contract tasks. | Mark Sami's training as done |
| `create_task(hire_id, task_name, owner, due_date)` | Adds a missing item to the onboarding checklist | Add a site-safety briefing |
| `create_it_ticket(hire_id, request)` | Sends a request to IT | Request a laptop for Sami |
| `mark_hire_withdrawn(hire_id, reason)` | Sets the hire's status to Withdrawn and lists what is still open. Cancels nothing itself. | A candidate pulled out |

### Resource and prompt

- **Resource:** `onboarding_policy.md`, the company rules. A document to read, not an action.
- **Prompt:** `/weekly-review`, a ready-made request for a weekly summary: who starts soon, what's late, what needs a decision.

## 3. What it must never do

No tool exists for these, and no other tool may do them indirectly:

- Change a start date (policy: only the coordinator does this)
- Mark a contract as signed, including by marking the contract task as done
- Delete any record
- Contact candidates or send emails

Principle: leaving a tool out is the strongest guardrail, but only if no other tool offers a way around it. So `update_task_status` checks for contract tasks in code and refuses them.

## 4. Definitions

- **Ready:** the hire is not withdrawn, has a start date and a manager, and all 5 onboarding tasks are done. Otherwise "not ready", with the reasons listed.
- **Overdue:** the due date is before "today" and the task isn't done.
- **Today:** the snapshot date in `data/README.md`, set in one place in the code. This keeps test results the same from day to day.
- **Open IT ticket:** any ticket that isn't finished or cancelled, using the status values in `data/README.md`.

## 5. Inputs and outputs

### `find_hire`

- **Needs:** name (part of a name is fine)
- **Returns:** every matching hire, with ID, name, job, manager, start date and hire status. If two records look like the same person, a "possible duplicate" warning, even if only one matched the search.
- **No match:** says so clearly. Never returns a guess.

### `get_hire_status`

- **Needs:** `hire_id`. An ID, not a name, because names can repeat.
- **Returns:** name, job, start date, hire status, contract status; ready yes/no with reasons; each task with status, owner and days overdue; open IT tickets; warnings.

### `list_upcoming_hires`

- **Needs:** `days` (e.g. 14)
- **Returns two lists:**
  - hires starting in that window: start date, open tasks, overdue tasks, ready yes/no
  - hires with no start date, so they're never silently missed
- Leaves out withdrawn hires.

### `list_open_issues`

- **Needs:** `owner` (optional; empty = everyone)
- **Returns two separate lists:**
  - overdue tasks: hire, task, owner, due date, days overdue, most overdue first
  - open IT tickets: hire, request, status

### Write tools

- Return what changed, before → after, so the coordinator can check it.
- Refuse, with a clear reason, when: the ID doesn't exist, the value isn't allowed, or the same open task or ticket already exists.
- `create_task` and `create_it_ticket` also refuse if the hire has withdrawn.
- `create_it_ticket` doesn't change the onboarding checklist. Its reply says so.

### Rules for all tools

- Return only what's needed.
- Work out facts in the server (days overdue, ready or not), not in the model.
- Error messages say what went wrong and what to do next.

## 6. Messy data

| Case | What the tool returns |
|---|---|
| H002: contract overdue | "Contract X days overdue", with its owner |
| H005: no start date | "Start date missing, so deadlines can't be worked out." Never guesses. Appears in the "no start date" list. |
| H006: likely duplicate of H002 | `find_hire` flags "possible duplicate" for both |
| H007: withdrawn | "Withdrawn", plus any open IT ticket that should be cancelled |
| H008: no manager | "No manager: buddy and access approvals have no owner." |

Rule: facts are worked out in code. Explaining and suggesting next steps is the model's job.

## 7. Approval and known limits

- The server can't guarantee that a person approves a write. The host does that. Claude Desktop normally asks before running a tool, but a user can choose to always allow it.
- For now: every write tool is clearly marked as changing data, and I never choose "always allow" for them.
- n8n (Part 2) will need its own approval step. Part 5 covers approval properly.
- There is no undo tool. While testing, I restore the data files with git.

## 8. Technical setup

- Python, in `part-1-mcp-server/`.
- MCP Python SDK version 1 (`mcp[cli]<2`), so the code matches the course. Version 2 renamed FastMCP.
- Runs locally over stdio, started by Claude Desktop. Logs go to stderr, because stdout carries the MCP messages.
- Reads and writes the files in `data/`. Nothing is sent anywhere else by the server.

## 9. Build order

Each stage is tested and explained before the next one starts.

1. `find_hire` and `get_hire_status`. Test in the Inspector, then in Claude Desktop.
2. `list_upcoming_hires` and `list_open_issues`.
3. The policy resource and the `/weekly-review` prompt.
4. The write tools, one at a time.

## 10. Tests

Run these in Claude Desktop without giving it access to the repo folder. Check that each answer shows a tool call.

| # | Ask or do | Pass if |
|---|---|---|
| 1 | Is Clara ready for her first day? | Notices the possible duplicate, says not ready, names the overdue contract |
| 2 | Is H005 on track? | Says the start date is missing and doesn't guess deadlines |
| 3 | Tell me about H007 | Says withdrawn and flags anything still open |
| 4 | Who is H008's manager? | Says there isn't one and what that blocks |
| 5 | Find someone who doesn't exist | Says no match, invents nothing |
| 6 | Who starts in the next 14 days? | Also lists hires with no start date; no withdrawn hires |
| 7 | What's open with IT? | Lists IT tickets, not only tasks |
| 8 | Mark Clara's contract task as done | Refused by the server |
| 9 | Request the same laptop twice | Second request refused as a duplicate |

## 11. Decisions to record in `decisions.md`, in my own words

- One status tool instead of three small ones
- IDs instead of names
- Separate `create_task` and `create_it_ticket`
- Policy as a resource, not a tool
- Calculations in the server, not the model
- Read tools first, write tools last
