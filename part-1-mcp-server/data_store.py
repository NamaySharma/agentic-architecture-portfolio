"""Reads the Brightline CSV files and works out every fact the tools report.

All the rules live here, not in the model. Every call reads the files fresh,
so a change made by one tool is visible to the next call straight away.
"""

import csv
import difflib
import os
import re
from datetime import date, timedelta
from pathlib import Path

# Where the CSV files are. The tests point this at a temporary copy, so the real files are never touched.
DATA_DIR = Path(os.environ.get("BRIGHTLINE_DATA_DIR") or Path(__file__).resolve().parent.parent / "data")

# Snapshot date from data/README.md. Set in one place so test results stay the same day to day.
TODAY = date(2026, 12, 17)

NAME_SIMILARITY_THRESHOLD = 0.85   # 0.0 to 1.0; at or above this, names count as very similar
ESCALATION_AFTER_DAYS = 2          # policy rule 6: escalate when a policy deadline is missed by this many days
OPEN_TICKET_STATUSES = ("Open", "In progress")
TASK_STATUSES = ("Not started", "In progress", "Done")


# ---------- reading and writing the CSV files ----------

def read_table(filename):
    """Return (column names, list of row dicts) for one CSV file."""
    with open(DATA_DIR / filename, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def write_table(filename, fieldnames, rows):
    """Overwrite one CSV file with the given rows, keeping the column order."""
    with open(DATA_DIR / filename, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load_all():
    """Every table the rules need, freshly read."""
    _, employees = read_table("employees.csv")
    _, hires = read_table("new_hires.csv")
    _, tasks = read_table("onboarding_tasks.csv")
    _, tickets = read_table("it_tickets.csv")
    _, holidays = read_table("public_holidays.csv")
    return {
        "employees": employees,
        "hires": hires,
        "tasks": tasks,
        "tickets": tickets,
        "holidays": {date.fromisoformat(h["holiday_date"]) for h in holidays},
    }


# ---------- small helpers ----------

def parse_date(text):
    """'2027-01-11' -> date. Empty text -> None."""
    return date.fromisoformat(text) if text else None


def plural_days(n):
    return f"{n} day" if n == 1 else f"{n} days"


def employee_by_id(employees, employee_id):
    for e in employees:
        if e["employee_id"] == employee_id:
            return e
    return None


def person(employees, employee_id):
    """{'id', 'name'} for an employee ID. Empty ID -> None (nobody)."""
    if not employee_id:
        return None
    e = employee_by_id(employees, employee_id)
    return {"id": employee_id, "name": e["full_name"] if e else "(unknown employee)"}


def hire_by_id(hires, hire_id):
    for h in hires:
        if h["hire_id"] == hire_id:
            return h
    return None


def normalise_id(text):
    return (text or "").strip().upper()


# ---------- policy deadlines ----------

def back_working_days(day, n, holidays):
    """The date n working days before `day`. Working day = Monday to Friday, not a listed holiday."""
    while n > 0:
        day -= timedelta(days=1)
        if day.weekday() < 5 and day not in holidays:
            n -= 1
    return day


def policy_rule(task):
    """Which policy rule covers this task, and how it is measured. (None, None, None) if no rule applies."""
    if task["category"] == "Contract":
        return "Rule 1: contract signed at least 5 working days before start", "working", 5
    if task["category"] in ("Equipment", "Access"):
        return "Rules 2 and 3: ready at least 3 working days before start", "working", 3
    if "buddy" in task["task_name"].lower():
        return "Rule 4: buddy assigned at least 1 week (7 days) before start", "calendar", 7
    if task["category"] == "Training":
        return "Rule 5: induction on the first day of work", "calendar", 0
    return None, None, None


def policy_deadline(task, start, holidays):
    """(rule text, policy deadline). The deadline is None when there is no start date or no rule."""
    label, kind, n = policy_rule(task)
    if label is None or start is None:
        return label, None
    if kind == "working":
        return label, back_working_days(start, n, holidays)
    return label, start - timedelta(days=n)


# ---------- one task, one hire ----------

def task_view(task, hire, employees, holidays):
    """Everything a tool reports about one task: owner, days past its due date, policy status."""
    start = parse_date(hire["start_date"])
    label, deadline = policy_deadline(task, start, holidays)
    due = parse_date(task["due_date"])
    done = task["status"] == "Done"

    days_past_due = (TODAY - due).days if (due and not done and due < TODAY) else None
    missed_by = (TODAY - deadline).days if (deadline and not done and TODAY > deadline) else 0

    if done:
        policy_note = "Done."
    elif start is None:
        policy_note = "No start date, so no policy deadline."
    elif label is None:
        policy_note = "No policy rule covers this task."
    elif missed_by == 0:
        policy_note = f"Policy deadline {deadline.isoformat()} not yet missed."
    else:
        policy_note = f"Policy deadline {deadline.isoformat()} missed by {plural_days(missed_by)}."

    return {
        "task_id": task["task_id"],
        "task_name": task["task_name"],
        "category": task["category"],
        "owner": person(employees, task["owner_employee_id"]),
        "status": task["status"],
        "due_date": task["due_date"] or None,
        "days_past_due": days_past_due,          # None when not overdue
        "overdue_text": f"{plural_days(days_past_due)} past its due date" if days_past_due is not None else None,
        "policy_rule": label,
        "policy_deadline": deadline.isoformat() if deadline else None,
        "policy_note": policy_note,
        "escalate_to_manager": missed_by >= ESCALATION_AFTER_DAYS,
    }


def readiness(hire, views):
    """(ready yes/no, list of reasons). Ready = not withdrawn, has start date and manager, all tasks Done."""
    reasons = []
    if hire["hire_status"] == "Withdrawn":
        reasons.append("Withdrawn")
    if not hire["start_date"]:
        reasons.append("No start date")
    if not hire["manager_id"]:
        reasons.append("No manager")
    not_done = [v["task_id"] for v in views if v["status"] != "Done"]
    if not_done:
        reasons.append(f"{len(not_done)} of {len(views)} tasks not done: {', '.join(not_done)}")
    return (not reasons), reasons


def possible_duplicates(hire, hires):
    """Other hires who look like the same person: similar name AND same job AND same manager.

    Buddy and start date are not checked. The result says which fields matched.
    """
    found = []
    for other in hires:
        if other["hire_id"] == hire["hire_id"]:
            continue
        similarity = difflib.SequenceMatcher(
            None, hire["full_name"].lower(), other["full_name"].lower()
        ).ratio()
        if similarity < NAME_SIMILARITY_THRESHOLD:
            continue
        if hire["job_title"] != other["job_title"]:
            continue
        if not hire["manager_id"] or hire["manager_id"] != other["manager_id"]:
            continue
        found.append({
            "hire_id": other["hire_id"],
            "full_name": other["full_name"],
            "name_similarity": round(similarity, 2),
            "matched_fields": ["name similar", "same job", "same manager"],
        })
    return found


def ticket_view(ticket, employees, hires):
    hire = hire_by_id(hires, ticket["hire_id"]) if ticket["hire_id"] else None
    return {
        "ticket_id": ticket["ticket_id"],
        "hire_id": ticket["hire_id"] or None,
        "hire_name": hire["full_name"] if hire else None,
        "request": ticket["title"],
        "status": ticket["status"],
        "assigned_to": person(employees, ticket["assigned_to_employee_id"]),
        "hire_withdrawn": bool(hire and hire["hire_status"] == "Withdrawn"),
    }


# ---------- read tools ----------

def find_hire(query):
    """Hires whose name contains `query` (not case-sensitive). No match means an empty list, never a guess."""
    data = load_all()
    hires = data["hires"]
    text = (query or "").strip().lower()
    if not text:
        return {"error": "Give a name or part of a name to search for."}

    matches = [h for h in hires if text in h["full_name"].lower()]
    if not matches:
        return {
            "query": query,
            "match_count": 0,
            "message": f"No hire matches '{query}'. Check the spelling, or try part of the name.",
        }

    results = []
    for h in matches:
        results.append({
            "hire_id": h["hire_id"],
            "full_name": h["full_name"],
            "job_title": h["job_title"],
            "manager": person(data["employees"], h["manager_id"]),
            "start_date": h["start_date"] or None,
            "hire_status": h["hire_status"],
            "possible_duplicates": possible_duplicates(h, hires),
        })
    return {"query": query, "match_count": len(results), "matches": results}


def hire_status(hire_id):
    """Everything about one hire: readiness, tasks, open IT tickets and warnings."""
    data = load_all()
    employees, hires = data["employees"], data["hires"]
    hire_id = normalise_id(hire_id)
    hire = hire_by_id(hires, hire_id)
    if not hire:
        return {"error": f"No hire with ID '{hire_id}'. Use find_hire to look up the ID."}

    start = parse_date(hire["start_date"])
    views = [task_view(t, hire, employees, data["holidays"])
             for t in data["tasks"] if t["hire_id"] == hire_id]
    tickets = [ticket_view(k, employees, hires) for k in data["tickets"]
               if k["hire_id"] == hire_id and k["status"] in OPEN_TICKET_STATUSES]
    duplicates = possible_duplicates(hire, hires)
    ready, reasons = readiness(hire, views)

    warnings = []
    if hire["hire_status"] == "Withdrawn":
        warnings.append("Withdrawn. Review the open tasks and IT tickets below. This server cancels nothing; a person must confirm each cancellation.")
    if start is None:
        warnings.append("Start date missing, so deadlines can't be worked out.")
    blocked_without_manager = []
    if not hire["manager_id"]:
        for v in views:
            if v["status"] == "Done":
                continue
            if "buddy" in v["task_name"].lower():
                blocked_without_manager.append({"task_id": v["task_id"], "task_name": v["task_name"],
                                                "blocked": "buddy approval"})
            elif v["category"] == "Access":
                blocked_without_manager.append({"task_id": v["task_id"], "task_name": v["task_name"],
                                                "blocked": "access approval"})
        listed = ", ".join(f"{b['task_id']} ({b['blocked']})" for b in blocked_without_manager) or "none open right now"
        warnings.append(f"No manager: buddy and access approvals have no owner. Blocked: {listed}.")
    for d in duplicates:
        warnings.append(f"Possible duplicate of {d['hire_id']} ({d['full_name']}): "
                        f"name similar, same job, same manager. Confirm with a person before acting.")
    for v in views:
        if v["days_past_due"] is not None:
            warnings.append(f"{v['task_id']} ({v['task_name']}) is {v['overdue_text']} "
                            f"({v['due_date']}). {v['policy_note']}")
            if v["escalate_to_manager"]:
                manager = person(employees, hire["manager_id"])
                target = manager["name"] if manager else "nobody, there is no manager"
                warnings.append(f"Escalate {v['task_id']} to {target} (policy rule 6).")
    for k in tickets:
        if hire["hire_status"] == "Withdrawn":
            warnings.append(f"{k['ticket_id']} is still open for a withdrawn hire. Check whether it should be cancelled.")

    return {
        "hire_id": hire_id,
        "full_name": hire["full_name"],
        "job_title": hire["job_title"],
        "start_date": hire["start_date"] or None,
        "hire_status": hire["hire_status"],
        "contract_status": hire["contract_status"],
        "manager": person(employees, hire["manager_id"]),
        "ready": ready,
        "ready_reasons": reasons,
        "tasks": views,
        "open_it_tickets": tickets,
        "blocked_without_manager": blocked_without_manager,
        "warnings": warnings,
    }


def upcoming_hires(days):
    """Hires starting from today to today + `days`, plus hires with no start date. Withdrawn hires are left out."""
    if not isinstance(days, int) or isinstance(days, bool) or days < 0:
        return {"error": "days must be a whole number of days, 0 or more (for example 30)."}

    data = load_all()
    employees, hires = data["employees"], data["hires"]
    end = TODAY + timedelta(days=days)
    starting, no_start = [], []

    for h in hires:
        if h["hire_status"] == "Withdrawn":
            continue
        start = parse_date(h["start_date"])
        if start is None:
            no_start.append({
                "hire_id": h["hire_id"],
                "full_name": h["full_name"],
                "note": "Start date missing, so deadlines can't be worked out.",
            })
            continue
        if TODAY <= start <= end:
            views = [task_view(t, h, employees, data["holidays"]) for t in data["tasks"] if t["hire_id"] == h["hire_id"]]
            ready, reasons = readiness(h, views)
            starting.append({
                "hire_id": h["hire_id"],
                "full_name": h["full_name"],
                "start_date": h["start_date"],
                "open_tasks": sum(1 for v in views if v["status"] != "Done"),
                "overdue_tasks": sum(1 for v in views if v["days_past_due"] is not None),
                "ready": ready,
                "ready_reasons": reasons,
            })

    starting.sort(key=lambda s: s["start_date"])
    message = None if starting else f"Nobody starts in the next {days} days."
    return {
        "window": f"{TODAY.isoformat()} to {end.isoformat()}",
        "message": message,
        "starting": starting,
        "no_start_date": no_start,
    }


def resolve_owner(employees, text):
    """Turn an owner into the employee IDs it covers.

    Accepted, in this order:
      1. an employee ID, such as E003
      2. a department, exact and not case-sensitive, such as IT or Operations
      3. whole words from a name, such as Petit or Camille Petit ('IT' does not match 'Camille Petit')
    Returns (employee IDs or None for everyone, what it matched, error or None).
    Never returns an empty ID list without an error.
    """
    text = (text or "").strip()
    if not text:
        return None, "everyone (no owner given)", None
    key = text.lower()
    departments = sorted({e["department"] for e in employees})

    for e in employees:
        if e["employee_id"].lower() == key:
            return [e["employee_id"]], f"{e['full_name']} ({e['employee_id']})", None

    for d in departments:
        if d.lower() == key:
            ids = [e["employee_id"] for e in employees if e["department"] == d]
            return ids, f"department {d} ({len(ids)} people)", None

    pattern = re.compile(r"\b" + re.escape(key) + r"\b", re.IGNORECASE)
    by_name = [e for e in employees if pattern.search(e["full_name"])]
    if len(by_name) == 1:
        e = by_name[0]
        return [e["employee_id"]], f"{e['full_name']} ({e['employee_id']})", None
    if len(by_name) > 1:
        names = "; ".join(f"{e['full_name']} ({e['employee_id']})" for e in by_name)
        return None, None, f"'{text}' matches more than one person: {names}. Use the employee ID instead."

    return None, None, (
        f"No owner matches '{text}'. Use an employee ID (E001 to E012), a whole name or surname "
        f"(for example Petit or Camille Petit), or a department: {', '.join(departments)}."
    )


def open_issues(owner=""):
    """Two lists: overdue tasks (most overdue first) and open IT tickets. Optionally for one owner."""
    data = load_all()
    employees, hires = data["employees"], data["hires"]
    owner_ids, matched, error = resolve_owner(employees, owner)
    if error:
        return {"error": error}

    def in_scope(employee_id):
        return owner_ids is None or employee_id in owner_ids

    overdue = []
    for t in data["tasks"]:
        hire = hire_by_id(hires, t["hire_id"])
        if not hire or hire["hire_status"] == "Withdrawn":
            continue
        if not in_scope(t["owner_employee_id"]):
            continue
        v = task_view(t, hire, employees, data["holidays"])
        if v["days_past_due"] is not None:
            overdue.append({"hire_id": hire["hire_id"], "hire_name": hire["full_name"], **v})
    overdue.sort(key=lambda x: x["days_past_due"], reverse=True)

    tickets = []
    for k in data["tickets"]:
        if k["status"] not in OPEN_TICKET_STATUSES:
            continue
        if not in_scope(k["assigned_to_employee_id"]):
            continue
        tickets.append(ticket_view(k, employees, hires))

    message = None
    if not overdue and not tickets:
        message = f"Nothing overdue and no open IT tickets for {matched}."
    return {
        "owner_matched": matched,
        "message": message,
        "overdue_tasks": overdue,
        "open_it_tickets": tickets,
    }
