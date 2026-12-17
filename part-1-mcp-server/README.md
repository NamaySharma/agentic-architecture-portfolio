# Part 1: Brightline HR MCP server

**Status: done.** An MCP server that lets an AI app (Claude Desktop) read and update Brightline's onboarding data for the HR coordinator. It reads and writes the CSV files in `../data/` and sends nothing anywhere else.

- Design, with the reasons for each choice: [`design.md`](design.md)
- Decisions: [`../decisions.md`](../decisions.md)
- Concept card: [`../concepts/part-1-mcp.md`](../concepts/part-1-mcp.md)

Placeholders used below:
- `<your-path>`: the folder that contains your clone, for example `C:\Users\<you>\projects`
- `<venv-path>`: a virtual environment folder outside the repo, for example `C:\Users\<you>\.venvs\brightline-mcp`

## What it does

**Read tools** (labelled read-only)

| Tool | What it answers |
|---|---|
| `find_hire(name)` | Turns a name into hire IDs. Partial names match. Flags possible duplicates. Never guesses. |
| `get_hire_status(hire_id)` | Ready or not (and why), each task with its owner, days past its due date and policy deadline, open IT tickets, and warnings. If the hire has no manager, it lists which buddy and access approvals that blocks. |
| `list_upcoming_hires(days)` | Who starts in the next N days, and whether they're ready. Lists hires with no start date. Leaves out withdrawn hires. |
| `list_open_issues(owner)` | Overdue tasks (most overdue first) and open IT tickets. Owner is optional: an employee ID (`E003`), a whole name (`Petit` or `Camille Petit`), or a department (`IT`, `Operations`). The reply says what matched. An unknown or ambiguous owner returns an error that lists the valid options, never an empty list. |

**Write tools** (labelled as changing data; each refuses bad input and returns before → after)

| Tool | What it does | Refuses |
|---|---|---|
| `update_task_status(task_id, new_status)` | Sets a task to `Not started`, `In progress` or `Done`. | Contract tasks, unknown IDs, values not allowed, a status it already has |
| `create_task(hire_id, task_name, owner, due_date)` | Adds an item to one hire's checklist. | Withdrawn hires, unknown IDs, bad dates, contract-type tasks, open duplicates |
| `create_it_ticket(hire_id, request)` | Sends a request to IT. Does not change the checklist. The reply lists the hire's other open tickets. | Withdrawn hires, unknown IDs, open requests with identical wording |
| `mark_hire_withdrawn(hire_id, reason)` | Sets the hire to Withdrawn and lists what is still open. Cancels nothing. | Already withdrawn, unknown IDs, no reason given |

**Resource:** `brightline://policy/onboarding`, the onboarding policy document (read-only).

**Prompt:** `/weekly-review`, a ready-made weekly summary request. It asks for the upcoming hires and the open issues, and reports only what the tools return.

**Never available:** deleting records, changing start dates, marking a contract as signed, sending emails or contacting candidates.

## Files

| File | What it is |
|---|---|
| `server.py` | Describes each tool to the AI, with its safety label. Holds the policy resource and the `/weekly-review` prompt. Starts the server. |
| `data_store.py` | Reads the CSV files and holds the rules: policy deadlines, ready, overdue, duplicates, upcoming hires, open issues, owner matching. |
| `writes.py` | The four write tools. Each one checks its input, changes one row, logs the change, and returns before → after. |
| `tests/run_tests.py` | Automated tests. Starts the server over real stdio, on a temporary copy of the data. |
| `design.md` | The design, with the test list and the decisions behind it. |
| `requirements.txt` | `mcp[cli]<2` (MCP Python SDK version 1). |

## How to run it

Create the virtual environment outside the repo (once):

```powershell
python -m venv <venv-path>
<venv-path>\Scripts\python.exe -m pip install -r requirements.txt
```

Run from the `part-1-mcp-server` folder inside your clone:

```powershell
cd <your-path>\agentic-architecture-portfolio\part-1-mcp-server
```

**Test in the MCP Inspector** (needs Node; opens in your browser):

```powershell
& <venv-path>\Scripts\mcp.exe dev server.py
```

**Connect Claude Desktop.** Add this to `%APPDATA%\Claude\claude_desktop_config.json` (create the file if it is missing), then restart Claude Desktop. Replace the two placeholders with your own paths. Keep the doubled backslashes; JSON needs them.

```json
{
  "mcpServers": {
    "brightline-hr": {
      "command": "<venv-path>\\Scripts\\python.exe",
      "args": ["<your-path>\\agentic-architecture-portfolio\\part-1-mcp-server\\server.py"]
    }
  }
}
```

**Run the automated tests.** They run on a temporary copy of `data/`. The real files are checked before and after.

```powershell
<venv-path>\Scripts\python.exe tests\run_tests.py
```

## Test results

**Automated:** 56 of 56 checks pass (`tests/run_tests.py`, run over real stdio, on a temporary copy of the data). The checks cover the design tests 1 to 9, the owner rules (employee ID, department, whole name, unknown owner, no owner, partial name, a surname shared by two people), the IT ticket checks, the write refusals with before → after results, and the safety rules. The real `data/` folder was unchanged after the run.

**Manual, in Claude Desktop:** 14 prompts were run. They exposed a bug: owner "IT" matched "Camille Petit", because the old owner match looked for letters anywhere in a name, and the tool returned an empty list. That bug is logged in [`../failure-log.md`](../failure-log.md). The fix passes the automated tests. **It has not yet been rechecked in Claude Desktop.**

## Known limits

- **Claude Desktop recheck pending.** The owner-matching fix has been tested automatically but not yet rerun in Claude Desktop.
- **One user, no permissions.** Anyone who can start this server can use every tool. Per-user rules come later.
- **No undo.** Every write is logged in `data/change_log.csv` with before and after. To restore, use git.
- **Writes change the real files.** When Claude Desktop runs a write, it changes `data/` directly. Only the tests use a copy.
- **Holidays cover December 2026 and January 2027 only** (`data/public_holidays.csv`). Policy deadlines for other dates need more rows.
- **Duplicates are a rule, not a guess.** Names must be at least 0.85 similar, and job and manager must match. A duplicate with a different job, manager, or a less similar name is not flagged.
- **Reworded IT duplicates are not caught.** `create_it_ticket` refuses only an open request with identical wording (ignoring case and spaces). "Laptop for Clara" is created even though "Laptop request for new Account Executive" is already open for H002. The reply lists the hire's other open tickets, and the coordinator must check them. This is deliberate: no fuzzy matching.
- **Owner matching is exact, not fuzzy.** A typo such as "Petti" is refused with the list of options. Two people sharing a surname are refused until the employee ID is given.
- **Policy deadlines depend on task category.** Tasks with category `Other` (created with `create_task`) have no policy deadline. Buddy tasks are recognised by the word "buddy" in the name.
- **The contract check is by name too.** Any task whose name contains "contract" is refused by `update_task_status`, even if it is not a contract task. This errs on the side of refusing.
- **Fixed IDs for the requester and IT.** IT tickets are always requested by E003 (the HR coordinator) and assigned to E007 (IT Support Lead). These are set in `writes.py`.
- **Sample data.** 12 employees, 8 hires, 40 tasks, 8 tickets. It is not a real company's volume.
- **No cancellation.** `mark_hire_withdrawn` lists open IT tickets but cannot cancel them. A person must do that.
