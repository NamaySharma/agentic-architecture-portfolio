"""Write tools. CHANGES DATA.

Each function checks its input, changes one row, appends a line to data/change_log.csv,
and returns before -> after so the coordinator can check it.

Nothing here deletes a row, changes a start date, marks a contract as signed, or contacts anyone.
"""

import csv
from datetime import date

import data_store as ds
from data_store import TODAY, TASK_STATUSES, OPEN_TICKET_STATUSES

REQUESTER_ID = "E003"   # the HR coordinator's employee ID, used as requester of IT tickets
IT_OWNER_ID = "E007"    # IT Support Lead, who receives the tickets


def _refused(reason):
    return {"status": "refused", "reason": reason}


def _log(tool, record_id, before, after, note=""):
    path = ds.DATA_DIR / "change_log.csv"
    is_new = not path.exists()
    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        if is_new:
            writer.writerow(["change_date", "tool", "record_id", "before", "after", "note"])
        writer.writerow([TODAY.isoformat(), tool, record_id, before, after, note])


def _next_id(rows, column, prefix):
    numbers = [int(r[column][len(prefix):]) for r in rows
               if r[column].startswith(prefix) and r[column][len(prefix):].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


def _is_contract_task(task):
    return task["category"] == "Contract" or "contract" in task["task_name"].lower()


def update_task_status(task_id, new_status):
    """CHANGES DATA. Set one task's status. Refuses contract tasks, unknown IDs and values that are not allowed."""
    task_id = ds.normalise_id(task_id)
    new_status = (new_status or "").strip()
    fieldnames, tasks = ds.read_table("onboarding_tasks.csv")
    task = next((t for t in tasks if t["task_id"] == task_id), None)
    if task is None:
        return _refused(f"No task with ID '{task_id}'. Check the ID, for example T006.")
    if _is_contract_task(task):
        return _refused(f"{task_id} is a contract task. This tool can't change contract tasks. "
                        "Contract signing is recorded by a person outside this tool.")
    if new_status not in TASK_STATUSES:
        return _refused(f"'{new_status}' is not an allowed status. Use one of: {', '.join(TASK_STATUSES)}.")
    if task["status"] == new_status:
        return _refused(f"{task_id} is already '{new_status}'. Nothing was changed.")

    before = {"status": task["status"], "completed_date": task["completed_date"] or None}
    task["status"] = new_status
    task["completed_date"] = TODAY.isoformat() if new_status == "Done" else ""
    ds.write_table("onboarding_tasks.csv", fieldnames, tasks)
    after = {"status": task["status"], "completed_date": task["completed_date"] or None}
    _log("update_task_status", task_id, before["status"], after["status"])
    return {"status": "done", "task_id": task_id, "hire_id": task["hire_id"],
            "task_name": task["task_name"], "before": before, "after": after}


def create_task(hire_id, task_name, owner, due_date):
    """CHANGES DATA. Add an item to one hire's onboarding checklist."""
    hire_id = ds.normalise_id(hire_id)
    task_name = (task_name or "").strip()
    data = ds.load_all()
    hire = ds.hire_by_id(data["hires"], hire_id)
    if hire is None:
        return _refused(f"No hire with ID '{hire_id}'. Use find_hire to look up the ID.")
    if hire["hire_status"] == "Withdrawn":
        return _refused(f"{hire_id} has withdrawn, so no new tasks can be added.")
    if not task_name:
        return _refused("Give the task name.")
    if "contract" in task_name.lower():
        return _refused("Contract tasks can't be added with this tool.")

    owner_id = ds.normalise_id(owner)
    if ds.employee_by_id(data["employees"], owner_id) is None:
        return _refused(f"No employee with ID '{owner_id}'. Use an ID such as E005.")
    try:
        ds.parse_date(due_date)
    except ValueError:
        return _refused("due_date must look like 2027-01-08 (year-month-day).")

    fieldnames, tasks = ds.read_table("onboarding_tasks.csv")
    for t in tasks:
        if t["hire_id"] == hire_id and t["task_name"].lower() == task_name.lower() and t["status"] != "Done":
            return _refused(f"{hire_id} already has an open task named '{task_name}' ({t['task_id']}). Nothing was added.")

    new_id = _next_id(tasks, "task_id", "T")
    open_before = sum(1 for t in tasks if t["hire_id"] == hire_id)
    row = {
        "task_id": new_id, "hire_id": hire_id, "task_name": task_name, "category": "Other",
        "owner_employee_id": owner_id, "due_date": due_date, "status": "Not started",
        "completed_date": "", "notes": "Added with create_task",
    }
    tasks.append(row)
    ds.write_table("onboarding_tasks.csv", fieldnames, tasks)
    _log("create_task", new_id, f"{hire_id} checklist: {open_before} tasks", f"{hire_id} checklist: {open_before + 1} tasks", task_name)
    return {"status": "done", "created": row,
            "checklist_size": {"before": open_before, "after": open_before + 1}}


def create_it_ticket(hire_id, request):
    """CHANGES DATA. Send a request to IT. Does not change the onboarding checklist."""
    hire_id = ds.normalise_id(hire_id)
    request = (request or "").strip()
    data = ds.load_all()
    hire = ds.hire_by_id(data["hires"], hire_id)
    if hire is None:
        return _refused(f"No hire with ID '{hire_id}'. Use find_hire to look up the ID.")
    if hire["hire_status"] == "Withdrawn":
        return _refused(f"{hire_id} has withdrawn, so no new IT requests can be raised.")
    if not request:
        return _refused("Describe the request, for example 'Laptop for Sami'.")

    fieldnames, tickets = ds.read_table("it_tickets.csv")
    for k in tickets:
        if (k["hire_id"] == hire_id and k["status"] in OPEN_TICKET_STATUSES
                and k["title"].strip().lower() == request.lower()):
            return _refused(f"An open IT ticket with the same request already exists for {hire_id} ({k['ticket_id']}). "
                            "Nothing was sent.")

    other_open = [{"ticket_id": k["ticket_id"], "request": k["title"], "status": k["status"]}
                  for k in tickets if k["hire_id"] == hire_id and k["status"] in OPEN_TICKET_STATUSES]
    new_id = _next_id(tickets, "ticket_id", "TK")
    row = {
        "ticket_id": new_id, "hire_id": hire_id, "requester_employee_id": REQUESTER_ID,
        "category": "General", "title": request, "priority": "Medium", "status": "Open",
        "opened_date": TODAY.isoformat(), "resolved_date": "", "assigned_to_employee_id": IT_OWNER_ID,
    }
    tickets.append(row)
    ds.write_table("it_tickets.csv", fieldnames, tickets)
    _log("create_it_ticket", new_id, "none", f"Open: {request}", hire_id)
    return {"status": "done", "created": row,
            "other_open_tickets_for_hire": other_open,
            "note": ("This request goes to IT only. The onboarding checklist was not changed. "
                     "The duplicate check only catches identical wording. Check other_open_tickets_for_hire "
                     "for a reworded version of this request.")}


def mark_hire_withdrawn(hire_id, reason):
    """CHANGES DATA. Set a hire's status to Withdrawn and list what is still open. Cancels nothing itself."""
    hire_id = ds.normalise_id(hire_id)
    reason = (reason or "").strip()
    data = ds.load_all()
    hire = ds.hire_by_id(data["hires"], hire_id)
    if hire is None:
        return _refused(f"No hire with ID '{hire_id}'. Use find_hire to look up the ID.")
    if hire["hire_status"] == "Withdrawn":
        return _refused(f"{hire_id} is already withdrawn. Nothing was changed.")
    if not reason:
        return _refused("Give a reason for the withdrawal.")

    fieldnames, hires = ds.read_table("new_hires.csv")
    row = ds.hire_by_id(hires, hire_id)
    before = row["hire_status"]
    row["hire_status"] = "Withdrawn"
    ds.write_table("new_hires.csv", fieldnames, hires)
    _log("mark_hire_withdrawn", hire_id, before, "Withdrawn", reason)

    open_tasks = [ds.task_view(t, row, data["employees"], data["holidays"])
                  for t in data["tasks"] if t["hire_id"] == hire_id and t["status"] != "Done"]
    open_tickets = [ds.ticket_view(k, data["employees"], data["hires"])
                    for k in data["tickets"] if k["hire_id"] == hire_id and k["status"] in OPEN_TICKET_STATUSES]
    return {
        "status": "done",
        "hire_id": hire_id,
        "before": {"hire_status": before},
        "after": {"hire_status": "Withdrawn"},
        "reason": reason,
        "open_tasks_to_review": [{"task_id": t["task_id"], "task_name": t["task_name"], "status": t["status"]}
                                 for t in open_tasks],
        "open_it_tickets_to_review": open_tickets,
        "note": "No record was deleted and nothing was cancelled. A person must cancel any open IT ticket.",
    }
