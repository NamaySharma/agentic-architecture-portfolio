"""Brightline HR MCP server (Part 1).

Runs locally over stdio, started by the MCP host (Claude Desktop, or the Inspector while testing).
Logs go to stderr, because stdout carries the MCP messages.

Read tools are labelled read-only. Write tools are labelled as changing data.
The rules are in data_store.py (reads) and writes.py (writes). This file only describes the tools.
"""

import logging
import sys

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

import data_store
import writes

logging.basicConfig(stream=sys.stderr, level=logging.INFO)

mcp = FastMCP("brightline-hr")

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
CHANGES_DATA = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)


# ---------- read tools ----------

@mcp.tool(annotations=READ_ONLY)
def find_hire(name: str) -> dict:
    """Read only. Find hires by name or part of a name. Returns each match with its hire ID, job, manager,
    start date and hire status. A possible_duplicates list names any other hire who looks like the same person.
    If nobody matches, says so. It never returns a guess."""
    return data_store.find_hire(name)


@mcp.tool(annotations=READ_ONLY)
def get_hire_status(hire_id: str) -> dict:
    """Read only. Everything about one hire, by hire ID (for example H002, not a name).
    Returns ready yes/no with reasons, each task with its owner, days past its due date and policy deadline,
    open IT tickets, and warnings (overdue, no start date, duplicates, withdrawn). If the hire has no manager,
    it lists which open buddy and access approvals that blocks (blocked_without_manager)."""
    return data_store.hire_status(hire_id)


@mcp.tool(annotations=READ_ONLY)
def list_upcoming_hires(days: int) -> dict:
    """Read only. Hires starting within the next `days` days (for example 30), with open and overdue task
    counts and ready yes/no. Also lists hires with no start date. Withdrawn hires are left out."""
    return data_store.upcoming_hires(days)


@mcp.tool(annotations=READ_ONLY)
def list_open_issues(owner: str = "") -> dict:
    """Read only. Two lists: overdue onboarding tasks (most overdue first) and open IT tickets.
    Optional owner, one of: an employee ID (for example E003), a whole name or surname (for example Petit or
    Camille Petit), or a department (for example IT or Operations, exact match, not case-sensitive).
    The reply says what the owner matched. If nothing matches, or more than one person does, it returns an
    error listing the valid options instead of an empty list. Empty owner means everyone."""
    return data_store.open_issues(owner)


# ---------- write tools ----------

@mcp.tool(annotations=CHANGES_DATA)
def update_task_status(task_id: str, new_status: str) -> dict:
    """CHANGES DATA. Set one onboarding task's status to 'Not started', 'In progress' or 'Done'.
    Refuses contract tasks, unknown task IDs and values that are not allowed. Returns before and after."""
    return writes.update_task_status(task_id, new_status)


@mcp.tool(annotations=CHANGES_DATA)
def create_task(hire_id: str, task_name: str, owner: str, due_date: str) -> dict:
    """CHANGES DATA. Add an item to one hire's onboarding checklist. owner is an employee ID (for example E005).
    due_date is YYYY-MM-DD. Refuses withdrawn hires, unknown IDs, contract tasks and open duplicates."""
    return writes.create_task(hire_id, task_name, owner, due_date)


@mcp.tool(annotations=CHANGES_DATA)
def create_it_ticket(hire_id: str, request: str) -> dict:
    """CHANGES DATA. Send a request to IT for one hire, for example 'Laptop for Sami'.
    Does not change the onboarding checklist. Refuses withdrawn hires, and refuses only an open request with
    identical wording. Before calling, check get_hire_status for similar requests already open. The reply lists
    the hire's other open tickets, so a reworded duplicate can be spotted."""
    return writes.create_it_ticket(hire_id, request)


@mcp.tool(annotations=CHANGES_DATA)
def mark_hire_withdrawn(hire_id: str, reason: str) -> dict:
    """CHANGES DATA. Set a hire's status to Withdrawn and list what is still open (tasks and IT tickets).
    Cancels nothing and deletes nothing. A person must cancel any open IT ticket."""
    return writes.mark_hire_withdrawn(hire_id, reason)


# ---------- resource and prompt ----------

@mcp.resource("brightline://policy/onboarding", name="onboarding_policy",
              description="Brightline onboarding policy: the rules the process is checked against.",
              mime_type="text/markdown")
def onboarding_policy() -> str:
    return (data_store.DATA_DIR / "onboarding_policy.md").read_text(encoding="utf-8")


@mcp.prompt(name="weekly-review",
            description="Weekly onboarding summary: who starts soon, what is late, what needs a decision.")
def weekly_review() -> str:
    return (
        "Prepare the weekly onboarding review for the HR coordinator. Use only the tool results, "
        "and do not invent names, dates or numbers.\n"
        "1. Call list_upcoming_hires with days=30. Say who starts soon, who is not ready and why, "
        "and list hires with no start date.\n"
        "2. Call list_open_issues. Say what is past its due date and on whom. Escalate to the manager "
        "only when a policy deadline has been missed by 2 days or more (policy rule 6).\n"
        "3. From the open IT tickets, say what needs a decision, and what should be cancelled for any withdrawn hire."
    )


if __name__ == "__main__":
    mcp.run()
