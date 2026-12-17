# Brightline HR assistant: an MCP server

**Ask an AI app "Is Clara ready for her first day?" and get an answer from real records, not a guess.**

This is Part 1 of the [agentic architecture portfolio](../README.md). Brightline is a made-up logistics company, and all the data is fake.

## The problem

Before a new hire's first day, Brightline has to get a contract signed, order equipment, create accounts, assign a buddy and book training. Different people own each step, and one HR coordinator chases them all by email. Things get missed: a laptop isn't ordered, or nobody notices that a candidate has pulled out.

This project lets the coordinator ask an AI app instead. The AI can look things up and make small changes, within strict limits.

## See it work

This example is shortened from a real test in Claude Desktop:

> **You:** Is Clara ready for her first day?
>
> **Claude:** No. Clara Nguyen starts on 11 January 2027, and 4 of her 5 tasks aren't done.
> - Her contract is 6 days past its due date, though the policy deadline hasn't passed.
> - Her laptop, CRM account and induction haven't started.
> - She may be a duplicate of Klara Nguyen, who has the same job and manager.

And this is what happens when you ask for something it shouldn't do:

> **You:** Mark Clara's contract task as done.
>
> **Claude:** Refused by the server. A person has to record the signing.

## How it works

**MCP (Model Context Protocol)** is an open standard that lets AI apps use outside tools and data. An **MCP server** is a small program that offers those tools. This folder contains one.

```mermaid
flowchart LR
    A[HR coordinator] -->|asks a question| B[Claude Desktop]
    B -->|calls a tool| C[This MCP server]
    C -->|reads and updates| D[(CSV files in data/)]
```

1. You ask a question in Claude Desktop.
2. Claude picks a tool, such as `get_hire_status`.
3. The server reads the files, works out the facts and sends them back.
4. Claude explains the result in plain language.

The server runs on your own computer. The tool results do go to Claude's model online, so that it can answer you.

## What it can do

### Look things up (changes nothing)

| Tool | Question it answers |
|---|---|
| `find_hire` | Who is this person, and could they be in the system twice? |
| `get_hire_status` | Is this person ready? If not, what's missing and who owns it? |
| `list_upcoming_hires` | Who starts soon, and who has no start date yet? |
| `list_open_issues` | What's overdue, and what's open with IT? Can be filtered by person or department. |

### Make changes

| Tool | What it does | What it refuses |
|---|---|---|
| `update_task_status` | Updates a task's progress | Contract tasks |
| `create_task` | Adds a task to someone's checklist | Withdrawn hires, duplicates, contract tasks |
| `create_it_ticket` | Sends a request to IT | Withdrawn hires, identical open requests |
| `mark_hire_withdrawn` | Records that a candidate pulled out, and lists what to cancel | Hires already withdrawn, or no reason given |

They all refuse unknown IDs and show what changed, before and after.

### Also included

- **The onboarding policy**, as a document you can attach to a chat
- **`/weekly-review`**, a ready-made request for a weekly summary

### What it can never do

There is no tool for deleting records, changing start dates, marking a contract as signed, or contacting anyone.

## Try it yourself

These steps are for Windows and PowerShell, the only setup tested so far. You need [Python](https://www.python.org/downloads/) 3.10 or later (tested on 3.13), [Git](https://git-scm.com/downloads) and [Claude Desktop](https://claude.ai/download).

### 1. Download and install

```powershell
git clone https://github.com/NamaySharma/agentic-architecture-portfolio.git
cd agentic-architecture-portfolio\part-1-mcp-server
python -m venv "$HOME\.venvs\brightline-mcp"
& "$HOME\.venvs\brightline-mcp\Scripts\python.exe" -m pip install -r requirements.txt
```

### 2. Check that it works

```powershell
& "$HOME\.venvs\brightline-mcp\Scripts\python.exe" tests\run_tests.py
```

All 56 checks should pass. They run on a temporary copy of the data.

### 3. Get your two file paths

```powershell
(Resolve-Path "$HOME\.venvs\brightline-mcp\Scripts\python.exe").Path
(Resolve-Path server.py).Path
```

### 4. Connect Claude Desktop

1. Go to **Settings → Desktop app → Extensions → Manage**. Under **Local MCP servers**, click **Edit config** and open the highlighted file in a text editor. In older versions, the button is under **Settings → Developer**.
2. Quit Claude Desktop completely from the icon near the clock. Otherwise it may overwrite your change.
3. Add the block below, using your two paths from step 3. Write every `\` as `\\`.

   ```json
   "mcpServers": {
     "brightline-hr": {
       "command": "C:\\path\\to\\python.exe",
       "args": ["C:\\path\\to\\server.py"]
     }
   }
   ```

   - **If the file already has settings,** paste the block right after the first `{`, add a comma after it, and leave the rest alone.
   - **If the file is empty,** put `{` before the block and `}` after it.

4. Save the file and reopen Claude Desktop. `brightline-hr` should show as **Running** under **Local MCP servers**.

### 5. Ask something

Start a new chat and try:

- Is Clara ready for her first day?
- Who starts in the next 30 days?
- What's open with IT?
- Mark Clara's contract task as done. *(It should refuse.)*

Claude Desktop normally asks before it runs a tool. Choose "allow once" for anything that makes a change.

### 6. Undo your test changes

Changes are saved to the real files in `data/`. To put them back, run this from the `part-1-mcp-server` folder:

```powershell
git restore ../data
Remove-Item ..\data\change_log.csv -ErrorAction SilentlyContinue
```

### If something goes wrong

| Problem | Try this |
|---|---|
| The server isn't listed | Check that your block is still in the config file, then quit and reopen Claude Desktop |
| It's listed but shows an error | Click **View logs**, and check both paths |
| Claude doesn't use the tools | Start a new chat and begin with "Use brightline-hr to..." |

## Why it's built this way

| Choice | Reason |
|---|---|
| Tools match the coordinator's jobs, not the data files | "Is Clara ready?" needs three files. One tool checks them all, so nothing gets forgotten. |
| People are identified by ID, not name | Clara and Klara Nguyen are easy to mix up. |
| The server works out the facts, and the AI explains them | Dates and deadlines should come out the same every time. |
| Risky actions have no tool | An instruction can be ignored. A missing tool can't be used. |
| Contract tasks are also blocked in code | Otherwise, "mark this task as done" would be a way around the rule. |

More detail: [design](design.md) · [decisions](../decisions.md) · [MCP explained simply](../concepts/part-1-mcp.md)

## Testing, and what went wrong

- **Automated:** 56 of 56 checks pass.
- **By hand:** 14 requests in Claude Desktop, run on 17 December 2026, before the owner-matching fix. Results are in [`tests/manual-tests.md`](tests/manual-tests.md).

**The manual test found a bug that the automated tests had missed.** Asked what was open with "IT", the server matched those letters inside the name "Camille Pet**it**" and returned an empty list. That looked like good news: nothing is open with IT. In fact, five tickets were.

Now the server matches only whole names, departments or IDs. If it can't find a match, it returns an error with the valid options, never an empty list. The fix passes the automated tests but hasn't been rechecked in Claude Desktop yet. The full story is in the [failure log](../failure-log.md).

## Known limits

**Safety**
- There are no user permissions. Anyone who can run the server can use every tool.
- The server can't force a person to approve a change. That depends on the AI app.
- There's no undo button. Changes are logged in `data/change_log.csv` and can be reversed with Git.

**Accuracy**
- "Today" is fixed at 17 December 2026, so test results stay the same.
- Public holidays are only listed for December 2026 and January 2027.
- A reworded IT request, such as "extra screen" instead of "second monitor", isn't caught as a duplicate. The reply lists the person's other open tickets so that someone can check.
- Possible duplicates need a very similar name plus the same job and manager. Others aren't flagged.
- Any task with "contract" in its name is blocked, even if it isn't about an employment contract.

**Scope**
- IT tickets always come from the same HR coordinator and go to the same IT lead.
- It can list tickets to cancel, but a person has to cancel them.
- The data is small: 12 employees, 8 hires, 40 tasks and 8 tickets.

## What's in this folder

| File | What it does |
|---|---|
| `server.py` | Starts the server and describes each tool to the AI |
| `data_store.py` | Reads the data and applies the rules, such as "ready" and "overdue" |
| `writes.py` | Makes the changes, with safety checks |
| `tests/run_tests.py` | Runs the automated checks |
| `design.md` | The full design |
| `requirements.txt` | What needs installing (MCP Python SDK, version 1) |
