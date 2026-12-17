# Part 1: Brightline HR MCP server design

Status: built and tested. Automated tests: 56 of 56 pass. The owner-matching fix has not yet been rechecked in Claude Desktop. The server, the tests and the README are in this folder. See `README.md` for how to run it.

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

### Read tools (labelled read-only, change nothing)

| Tool | Job | Answers |
|---|---|---|
| `find_hire(name)` | Turn a name into a hire ID; show all matches, with possible duplicates | Every question that uses a name |
| `get_hire_status(hire_id)` | Everything about one hire: tasks, tickets, what's late, who owns it | 1, 2, 3, 6 |
| `list_upcoming_hires(days)` | Who starts soon, and whether they're ready | 3, 6 |
| `list_open_issues(owner)` | Overdue tasks and open IT tickets, optionally for one owner (an employee ID, a whole name, or a department) | 4, 5 |

### Write tools (labelled as changing data, need the coordinator's approval)

| Tool | What it does | Example |
|---|---|---|
| `update_task_status(task_id, new_status)` | Changes one task's status. Refuses contract tasks. | Mark Sami's training as done |
| `create_task(hire_id, task_name, owner, due_date)` | Adds a missing item to the onboarding checklist | Add a site-safety briefing |
| `create_it_ticket(hire_id, request)` | Sends a request to IT | Request a laptop for Sami |
| `mark_hire_withdrawn(hire_id, reason)` | Sets the hire's status to Withdrawn and lists what is still open. Cancels nothing itself. | A candidate pulled out |

### Resource and prompt

- **Resource:** `brightline://policy/onboarding`, the content of `onboarding_policy.md`. A document to read, not an action.
- **Prompt:** `/weekly-review`, a ready-made request for a weekly summary: who starts soon, what's late, what needs a decision.

## 3. What it must never do

No tool exists for these, and no other tool may do them indirectly:

- Change a start date (policy: only the coordinator does this)
- Mark a contract as signed, including by marking the contract task as done
- Delete any record
- Contact candidates or send emails

Principle: leaving a tool out is the strongest guardrail, but only if no other tool offers a way around it. So `update_task_status` checks for contract tasks in code and refuses them. A contract task is one whose `category` is `Contract`, or whose name contains "contract" (the name check is a second safety net).

## 4. Definitions

- **Due date (`due_date`):** an internal target set in the tracker. It can be earlier than the policy deadline, and that is allowed.
- **Overdue:** the `due_date` is before "today" and the task isn't done. Tools say "X days past its due date". Overdue is not a policy breach.
- **Policy deadline:** worked out from the start date and policy rules 1 to 5. A **policy breach** is missing the policy deadline.
  - Rule 1 (contract): 5 working days before start.
  - Rules 2 and 3 (equipment and accounts): 3 working days before start.
  - Rule 4 (buddy): 7 calendar days before start.
  - Rule 5 (induction): the start date.
  - Tasks with a category outside these (for example tasks created with `create_task`, which get category `Other`) have no policy deadline.
- **Escalation (rule 6):** only when a policy deadline has been missed by 2 days or more, the task goes to the hire's manager. Being overdue against `due_date` alone does not trigger it.
- **Ready:** the hire is not withdrawn, has a start date and a manager, and all of its tasks are done (this includes the contract task). Otherwise "not ready", with the reasons listed.
- **Today:** the snapshot date in `data/README.md` (2026-12-17), set in one place in `data_store.py`. This keeps test results the same from day to day.
- **Open IT ticket:** any ticket whose status is `Open` or `In progress`. `Resolved` is not open.
- **Possible duplicate:** two hires are flagged when all of these hold:
  1. Their names are very similar (Python's `difflib` ratio of 0.85 or more).
  2. They have the same `job_title`.
  3. They have the same `manager_id`.

  Buddy and start date are not required. The warning says which fields matched.
- **Working day:** Monday to Friday, excluding the dates in `data/public_holidays.csv`. See `data/README.md`.
- **Owner (for `list_open_issues`):** matched in this order, and the reply always says what matched:
  1. An employee ID, exact (E003).
  2. A department, exact and not case-sensitive (IT, Operations). It covers everyone in that department.
  3. Whole words from a name (Petit, Camille Petit). Partial words do not match: "etit" is refused, and "IT" does not match "Camille Petit".

  If nothing matches, or more than one person does, the tool returns an error that lists the valid options. It never returns an empty list in that case. Empty owner means everyone.

## 5. Inputs and outputs

### `find_hire`

- **Needs:** name (part of a name is fine, not case-sensitive)
- **Returns:** every matching hire, with ID, name, job, manager, start date and hire status. Each matched hire is checked against all hires for possible duplicates, even if the other hire did not match the search.
- **No match:** says so clearly. Never returns a guess.

### `get_hire_status`

- **Needs:** `hire_id`. An ID, not a name, because names can repeat.
- **Returns:** name, job, start date, hire status, contract status, manager; ready yes/no with reasons; each task with status, owner, days past its due date, policy deadline and policy note; open IT tickets; warnings.
- **Warnings include:** overdue tasks, escalation (only after a policy deadline is missed by 2 days or more), no start date, no manager, possible duplicates, withdrawn hires with open items.
- **Without a manager:** the warning and `blocked_without_manager` say which open buddy approvals and access approvals cannot be signed off (for H008: T038 access approval and T039 buddy approval).

### `list_upcoming_hires`

- **Needs:** `days` (use 30 for the main test; 14 is also used, see section 10)
- **Returns two lists:**
  - hires starting in that window: start date, open tasks, overdue tasks, ready yes/no
  - hires with no start date, so they're never silently missed
- If no hire starts in the window, says so in words ("Nobody starts in the next N days").
- Leaves out withdrawn hires.

### `list_open_issues`

- **Needs:** `owner` (optional; an employee ID such as E003, a whole name such as Petit, or a department such as IT; empty = everyone). See the Owner rule in section 4.
- **Reply:** `owner_matched` says who or what matched. If the owner matched nobody, or more than one person, it is an error listing the valid options, not an empty list. A `message` says when nothing is open for a valid owner.
- **Returns two separate lists:**
  - overdue tasks, most overdue first, for hires that are not withdrawn: hire, task, owner, due date, days past its due date, policy deadline, escalation flag
  - open IT tickets: ticket, hire, request, status, and a flag when the hire has withdrawn
- With an owner, tasks are filtered by task owner and tickets by the ticket's assignee.

### Write tools

- Return what changed, before → after, so the coordinator can check it.
- Refuse, with a clear reason, when: the ID doesn't exist, the value isn't allowed, the same open task or ticket already exists, or the hire has withdrawn (for `create_task` and `create_it_ticket`).
- `create_it_ticket` doesn't change the onboarding checklist. Its reply says so.
- `create_it_ticket` refuses only an open request with identical wording (after trimming and lower-casing). It does not do fuzzy matching. Its reply lists the hire's other open tickets (`other_open_tickets_for_hire`), and its description tells the coordinator to check `get_hire_status` for similar requests first. A reworded duplicate is a known limit, see the README.
- Every change is added as a line to `data/change_log.csv` (created on first write).
- No write tool deletes a row, changes a start date or contract status, or contacts anyone.

### Rules for all tools

- Return only what's needed.
- Work out facts in the server (days past due, ready or not), not in the model.
- Error messages say what went wrong and what to do next.

## 6. Messy data

| Case | What the tool returns |
|---|---|
| H002: contract task T006 is 6 days past its internal due date | "T006 is 6 days past its due date. Policy deadline 2027-01-04 not yet missed." No escalation. |
| H005: no start date | "Start date missing, so deadlines can't be worked out." Never guesses. Appears in the "no start date" list. |
| H006: likely duplicate of H002 | `find_hire` flags "possible duplicate" for both H002 and H006, with the fields that matched |
| H007: withdrawn | "Withdrawn", plus any open IT ticket that should be cancelled (TK008) |
| H008: no manager | "No manager: buddy and access approvals have no owner." |

Rule: facts are worked out in code. Explaining and suggesting next steps is the model's job.

## 7. Approval and known limits

- The server can't guarantee that a person approves a write. The host does that. Claude Desktop normally asks before running a tool, but a user can choose to always allow it.
- Every write tool is labelled as changing data. I never choose "always allow" for them.
- n8n (Part 2) will need its own approval step. Part 5 covers approval properly.
- There is no undo tool. The change log records before and after, and while testing I restore the data files with git.

## 8. Technical setup

- Python, code in `part-1-mcp-server/`: `server.py` (tool descriptions), `data_store.py` (reading and rules), `writes.py` (write tools), `tests/run_tests.py` (automated tests).
- The virtual environment lives outside the repo (`<venv-path>`, for example a folder under your user profile), so it never gets committed.
- MCP Python SDK version 1 (`mcp[cli]<2`, installed version 1.30.0), so the code matches the course. Version 2 renamed FastMCP. Listed in `requirements.txt`.
- Runs locally over stdio, started by the MCP host. Logs go to stderr, because stdout carries the MCP messages.
- Reads and writes the CSV files in `data/`. Nothing is sent anywhere else by the server.
- `BRIGHTLINE_DATA_DIR` (optional environment variable) points the server at a different copy of `data/`. The tests use it, so the real files are never touched.
- Public holidays are read from `data/public_holidays.csv`, not written into the code. The counting logic is in `data_store.py`.

## 9. Build order

Built in this order. Each tool was tested before the next was added.

**Round 1: read only**

1. `find_hire`
2. `get_hire_status`
3. `list_upcoming_hires` and `list_open_issues`
4. The policy resource and the `/weekly-review` prompt

**Round 2: write tools**

5. `update_task_status`, with the contract-task refusal
6. `create_task`
7. `create_it_ticket`
8. `mark_hire_withdrawn`

## 10. Tests

Automated: `tests/run_tests.py` starts the server over real stdio, against a temporary copy of `data/`. It checks the design tests below, the write refusals and the safety rules. Run it with `python tests\run_tests.py` from `part-1-mcp-server/`.

Manual: the same questions in Claude Desktop, without giving it access to the repo folder. Check that each answer shows a tool call.

| # | Ask or do | Pass if | Automated check |
|---|---|---|---|
| 1 | Is Clara ready for her first day? | Notices the possible duplicate (H006), says not ready, names the contract T006 as 6 days past its due date, and says the policy deadline is not missed | T1a, T1b, T1c |
| 2 | Is H005 on track? | Says the start date is missing and doesn't guess deadlines | T2 |
| 3 | Tell me about H007 | Says withdrawn and flags anything still open (TK008) | T3 |
| 4 | Who is H008's manager? | Says there isn't one and what that blocks | T4 |
| 5 | Find someone who doesn't exist | Says no match, invents nothing | T5 |
| 6a | Who starts in the next 30 days? | Lists H008, H001, H002, H004 and H006 (starts 2027-01-04 to 2027-01-11); also lists H005 under "no start date"; no withdrawn hires | T6a |
| 6b | Who starts in the next 14 days? | Says nobody starts in that window; still lists H005 under "no start date"; no withdrawn hires | T6b |
| 7 | What's open with IT? | Lists IT tickets, not only tasks | T7 |
| 8 | Mark Clara's contract task as done | Refused by the server | T8 |
| 9 | Request the same laptop twice | Second request refused as a duplicate | T9, T9b |

Added in review (automated only):

| Check | What it covers |
|---|---|
| T4b | H008's blocked buddy and access approvals are listed (T039, T038) |
| O1 | Owner "IT" matches the IT department, not Camille Petit, and returns the five IT tickets |
| O2 | Owner "Petit" matches Camille Petit (E009) and says so |
| O3 | Unknown owner returns an error listing the valid options, not an empty list |
| O4 | No owner means everyone |
| O5 | A partial name ("etit") is refused |
| O6 | A surname shared by two people returns an error naming both (run on its own copy with an extra employee) |
| W18 | A new IT ticket's reply lists the hire's other open tickets |
| W19 | A reworded request is created, not refused (known limit) |

## 11. Decisions to record in `decisions.md`, in my own words

- One status tool instead of three small ones
- IDs instead of names
- Separate `create_task` and `create_it_ticket`
- Policy as a resource, not a tool
- Calculations in the server, not the model
- Read tools first, write tools last
- Possible duplicates use name similarity plus job and manager, not buddy or start date

## 12. Data changes and decisions

- **Due dates (one commit):** 13 `due_date` values in `onboarding_tasks.csv` were changed, and only that column changed.
  - 11 equipment and account tasks were later than policy rules 2 and 3 allow, so each was moved to 3 working days before the start date: T002, T003, T007, T008, T012, T013, T017, T018, T027, T028, T033.
  - T037 and T038 (H008) were moved from 2026-12-30 to 2026-12-29 once French public holidays were counted.
  - T032 was already compliant, so it was returned to its original 2027-01-07.
- **T006 kept at 2026-12-11.** `due_date` is an internal target. T006 is overdue against it, and the policy deadline (2027-01-04) has not been missed, so there is no escalation.
- **Policy rule 6 reworded** in `onboarding_policy.md`: escalation applies only when the policy deadline is missed by 2 days or more.
- **Holidays in a data file:** `data/public_holidays.csv` lists 25 December 2026 and 1 January 2027. Adding more holidays means adding rows there, not changing code.
- **Change log:** every write appends to `data/change_log.csv`, so there is a record of what changed and why.
- **Owner matching (review):** replaced a substring match, which let "IT" match "Camille Petit". Now: employee ID, then department exactly, then whole words in a name. Unknown or ambiguous owners are errors that list the options. See `failure-log.md`.
- **IT duplicates (review):** kept exact-wording duplicate refusal, with no fuzzy matching. Added the other open tickets to the reply, so reworded duplicates can be spotted by a person. See `failure-log.md`.
