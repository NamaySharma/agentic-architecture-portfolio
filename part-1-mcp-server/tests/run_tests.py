"""Automated tests for the Brightline HR MCP server, run over real stdio.

- The server is started as a separate process, the same way Claude Desktop starts it.
- Every test runs against a temporary copy of data/ (set with BRIGHTLINE_DATA_DIR).
  The real data/ folder is checked before and after, and must not change.
- Run from the part-1-mcp-server folder:
      python tests\\run_tests.py
"""

import asyncio
import csv
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PART_DIR = Path(__file__).resolve().parent.parent   # part-1-mcp-server
REAL_DATA = PART_DIR.parent / "data"
SERVER = PART_DIR / "server.py"

results = []


def check(name, passed, detail=""):
    results.append((name, passed))
    status = "PASS" if passed else "FAIL"
    print(f"{status}  {name}" + ("" if passed else f"\n        got: {detail}"))


def folder_hash(folder):
    digest = hashlib.sha256()
    for path in sorted(folder.glob("*")):
        if path.is_file():
            digest.update(path.name.encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


async def call(session, tool, args):
    """Call a tool and return its parsed JSON reply."""
    result = await session.call_tool(tool, args)
    text = result.content[0].text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"_raw": text, "_isError": result.isError}


def task(reply, task_id):
    return next((t for t in reply["tasks"] if t["task_id"] == task_id), None)


async def read_tests(session, data_copy):
    # test 1: "Is Clara ready?" - duplicate and overdue contract
    r = await call(session, "find_hire", {"name": "Clara"})
    dup_ids = [d["hire_id"] for m in r.get("matches", []) for d in m["possible_duplicates"]]
    check("T1a find_hire 'Clara' finds H002 and flags possible duplicate H006",
          r.get("match_count") == 1 and r["matches"][0]["hire_id"] == "H002" and dup_ids == ["H006"], r)

    s = await call(session, "get_hire_status", {"hire_id": "H002"})
    t006 = task(s, "T006") or {}
    check("T1b get_hire_status H002: not ready, T006 is 6 days past its due date",
          s.get("ready") is False and t006.get("days_past_due") == 6, s)
    check("T1c H002 policy deadline not missed, so no escalation (rule 6)",
          t006.get("policy_deadline") == "2027-01-04" and t006.get("escalate_to_manager") is False
          and not any(w.startswith("Escalate") for w in s["warnings"]), t006)

    # test 2: H005 has no start date and no invented deadlines
    s = await call(session, "get_hire_status", {"hire_id": "H005"})
    check("T2 H005: start date missing, no deadlines worked out",
          s.get("start_date") is None
          and all(t["days_past_due"] is None and t["policy_deadline"] is None for t in s["tasks"])
          and any("Start date missing" in w for w in s["warnings"]), s)

    # test 3: H007 withdrawn, open items flagged
    s = await call(session, "get_hire_status", {"hire_id": "H007"})
    check("T3 H007: withdrawn, open ticket TK008 flagged",
          s.get("hire_status") == "Withdrawn"
          and any(k["ticket_id"] == "TK008" for k in s["open_it_tickets"])
          and any("withdrawn" in w.lower() and "TK008" in w for w in s["warnings"]), s)

    # test 4: H008 has no manager, and the warning says what it blocks
    s = await call(session, "get_hire_status", {"hire_id": "H008"})
    check("T4 H008: no manager, and the warning says what that blocks",
          s.get("manager") is None
          and any(w.startswith("No manager: buddy and access approvals have no owner.") for w in s["warnings"]), s)
    blocked = {b["task_id"]: b["blocked"] for b in s.get("blocked_without_manager", [])}
    check("T4b H008: the open buddy and access approvals are listed as blocked (T039 buddy, T038 access)",
          blocked == {"T038": "access approval", "T039": "buddy approval"}, blocked)

    # test 5: nobody matches
    r = await call(session, "find_hire", {"name": "Zzyzx"})
    check("T5 find_hire 'Zzyzx': no match, no guess",
          r.get("match_count") == 0 and "matches" not in r, r)

    # test 6a: 30 days
    r = await call(session, "list_upcoming_hires", {"days": 30})
    starting = {h["hire_id"] for h in r["starting"]}
    no_start = {h["hire_id"] for h in r["no_start_date"]}
    check("T6a next 30 days: H008, H001, H002, H004, H006; H005 in no-start list; H007 (withdrawn) left out",
          starting == {"H008", "H001", "H002", "H004", "H006"} and no_start == {"H005"} and "H007" not in starting, r)

    # test 6b: 14 days
    r = await call(session, "list_upcoming_hires", {"days": 14})
    check("T6b next 14 days: says nobody starts, still lists H005, no withdrawn hires",
          r["starting"] == [] and r["message"] == "Nobody starts in the next 14 days."
          and [h["hire_id"] for h in r["no_start_date"]] == ["H005"], r)

    r = await call(session, "list_upcoming_hires", {"days": -1})
    check("T6c negative days refused", "error" in r, r)

    # test 7: IT tickets, not only tasks
    r = await call(session, "list_open_issues", {})
    ticket_ids = {k["ticket_id"] for k in r["open_it_tickets"]}
    check("T7 list_open_issues: lists the 5 open IT tickets, not only tasks",
          ticket_ids == {"TK002", "TK003", "TK004", "TK006", "TK008"}, ticket_ids)
    check("T7b list_open_issues: overdue list is T006 only",
          [t["task_id"] for t in r["overdue_tasks"]] == ["T006"], r["overdue_tasks"])

    r = await call(session, "list_open_issues", {"owner": "E003"})
    check("T7c list_open_issues for an owner by ID", [t["task_id"] for t in r["overdue_tasks"]] == ["T006"], r)
    r = await call(session, "list_open_issues", {"owner": "E999"})
    check("T7d unknown owner refused", "error" in r, r)

    # owner matching: department, whole name, unknown, no owner, partial name
    r = await call(session, "list_open_issues", {"owner": "IT"})
    it_tickets = {k["ticket_id"] for k in r.get("open_it_tickets", [])}
    check("O1 owner 'IT' matches the IT department (not Camille Petit), and returns the IT tickets",
          "error" not in r and r["owner_matched"].startswith("department IT")
          and it_tickets == {"TK002", "TK003", "TK004", "TK006", "TK008"}, r)

    r = await call(session, "list_open_issues", {"owner": "Petit"})
    check("O2 owner 'Petit' matches Camille Petit (E009) and says so",
          "error" not in r and r["owner_matched"] == "Camille Petit (E009)"
          and r["overdue_tasks"] == [] and r["open_it_tickets"] == [], r)

    r = await call(session, "list_open_issues", {"owner": "Zzyzx"})
    check("O3 unknown owner returns an error listing the valid options, not an empty list",
          "error" in r and "or a department:" in r["error"] and "IT" in r["error"] and "overdue_tasks" not in r, r)

    r = await call(session, "list_open_issues", {"owner": ""})
    check("O4 no owner means everyone and says so",
          r.get("owner_matched", "").startswith("everyone") and [t["task_id"] for t in r["overdue_tasks"]] == ["T006"]
          and len(r["open_it_tickets"]) == 5, r)

    r = await call(session, "list_open_issues", {"owner": "etit"})
    check("O5 a partial name ('etit' inside 'Petit') is refused, not matched",
          "error" in r and "overdue_tasks" not in r, r)

    # resource and prompt
    res = await session.read_resource("brightline://policy/onboarding")
    policy_text = res.contents[0].text
    check("R1 policy resource returns onboarding_policy.md (rule 6 wording)",
          "policy deadline" in policy_text and "Escalation" in policy_text, policy_text[:200])
    prompt = await session.get_prompt("weekly-review")
    prompt_text = prompt.messages[0].content.text
    check("P1 /weekly-review prompt points at the read tools",
          "list_upcoming_hires" in prompt_text and "list_open_issues" in prompt_text, prompt_text[:200])


async def write_tests(session, data_copy):
    # test 8: contract tasks are refused
    r = await call(session, "update_task_status", {"task_id": "T006", "new_status": "Done"})
    check("T8 update_task_status on contract task T006 is refused",
          r.get("status") == "refused" and "contract" in r["reason"].lower(), r)
    r = await call(session, "update_task_status", {"task_id": "T031", "new_status": "Done"})
    check("T8b another contract task (T031, H007) is refused too",
          r.get("status") == "refused", r)

    # test 9: same request twice
    r1 = await call(session, "create_it_ticket", {"hire_id": "H001", "request": "Laptop for Sami"})
    r2 = await call(session, "create_it_ticket", {"hire_id": "H001", "request": "Laptop for Sami"})
    check("T9 first laptop request is created", r1.get("status") == "done", r1)
    check("T9b second identical request is refused as a duplicate",
          r2.get("status") == "refused" and "already exists" in r2["reason"], r2)

    # task status changes (before -> after)
    r = await call(session, "update_task_status", {"task_id": "T002", "new_status": "Done"})
    check("W1 T002 set to Done: before In progress, after Done, completed date set",
          r.get("status") == "done" and r["before"]["status"] == "In progress"
          and r["after"]["status"] == "Done" and r["after"]["completed_date"] == "2026-12-17", r)
    t002 = next(t for t in read_rows(data_copy / "onboarding_tasks.csv") if t["task_id"] == "T002")
    check("W1b the change is saved in the copied file", t002["status"] == "Done", t002)

    r = await call(session, "update_task_status", {"task_id": "T002", "new_status": "Done"})
    check("W2 same status again is refused", r.get("status") == "refused" and "already" in r["reason"], r)
    r = await call(session, "update_task_status", {"task_id": "T999", "new_status": "Done"})
    check("W3 unknown task ID refused", r.get("status") == "refused", r)
    r = await call(session, "update_task_status", {"task_id": "T003", "new_status": "Finished"})
    check("W4 status not in the allowed list refused", r.get("status") == "refused", r)
    r = await call(session, "update_task_status", {"task_id": "T036", "new_status": "Done"})
    check("W5 H008 contract task T036 refused", r.get("status") == "refused", r)

    # create_task
    r = await call(session, "create_task", {"hire_id": "H001", "task_name": "Site safety briefing",
                                            "owner": "E005", "due_date": "2027-01-08"})
    check("W6 create_task adds T041 and reports the checklist 5 -> 6",
          r.get("status") == "done" and r["created"]["task_id"] == "T041"
          and r["checklist_size"] == {"before": 5, "after": 6}, r)
    r = await call(session, "create_task", {"hire_id": "H001", "task_name": "Site safety briefing",
                                            "owner": "E005", "due_date": "2027-01-08"})
    check("W7 same open task twice refused", r.get("status") == "refused" and "already has" in r["reason"], r)
    r = await call(session, "create_task", {"hire_id": "H001", "task_name": "Badge photo",
                                            "owner": "E999", "due_date": "2027-01-08"})
    check("W8 unknown owner ID refused", r.get("status") == "refused", r)
    r = await call(session, "create_task", {"hire_id": "H001", "task_name": "Badge photo",
                                            "owner": "E005", "due_date": "next week"})
    check("W9 bad due date refused", r.get("status") == "refused", r)
    r = await call(session, "create_task", {"hire_id": "H001", "task_name": "Sign contract amendment",
                                            "owner": "E003", "due_date": "2027-01-08"})
    check("W10 contract-type task refused", r.get("status") == "refused" and "contract" in r["reason"].lower(), r)
    r = await call(session, "create_task", {"hire_id": "H999", "task_name": "Badge photo",
                                            "owner": "E005", "due_date": "2027-01-08"})
    check("W11 unknown hire refused", r.get("status") == "refused", r)

    # mark_hire_withdrawn
    r = await call(session, "mark_hire_withdrawn", {"hire_id": "H003", "reason": "Candidate pulled out"})
    check("W12 H003 withdrawn: before Active, after Withdrawn, open items listed",
          r.get("status") == "done" and r["before"]["hire_status"] == "Active"
          and r["after"]["hire_status"] == "Withdrawn"
          and any(k["ticket_id"] == "TK006" for k in r["open_it_tickets_to_review"])
          and len(r["open_tasks_to_review"]) == 5, r)
    r = await call(session, "mark_hire_withdrawn", {"hire_id": "H003", "reason": "again"})
    check("W13 withdrawing twice refused", r.get("status") == "refused", r)
    r = await call(session, "create_task", {"hire_id": "H003", "task_name": "Badge photo",
                                            "owner": "E005", "due_date": "2027-01-08"})
    check("W14 create_task on a withdrawn hire refused", r.get("status") == "refused", r)
    r = await call(session, "create_it_ticket", {"hire_id": "H003", "request": "Laptop"})
    check("W15 create_it_ticket on a withdrawn hire refused", r.get("status") == "refused", r)
    r = await call(session, "mark_hire_withdrawn", {"hire_id": "H007", "reason": "again"})
    check("W16 H007 already withdrawn refused", r.get("status") == "refused", r)
    s = await call(session, "get_hire_status", {"hire_id": "H003"})
    check("W17 H003 now shows as withdrawn and not ready",
          s["hire_status"] == "Withdrawn" and s["ready"] is False, s)

    # IT ticket duplicates: identical wording is refused; a reworded one is created but its reply lists the
    # hire's other open tickets so the coordinator can spot it (known limit, see README)
    r = await call(session, "create_it_ticket", {"hire_id": "H002", "request": "Headset for Clara"})
    others = {k["ticket_id"]: k["request"] for k in r.get("other_open_tickets_for_hire", [])}
    check("W18 new ticket for H002 lists its other open tickets (includes TK002)",
          r.get("status") == "done" and others.get("TK002") == "Laptop request for new Account Executive", r)
    r = await call(session, "create_it_ticket", {"hire_id": "H002", "request": "Laptop for Clara"})
    check("W19 reworded laptop request for H002 is NOT caught (known limit), so it is created",
          r.get("status") == "done" and any(k["ticket_id"] == "TK002" for k in r["other_open_tickets_for_hire"]), r)


async def safety_tests(session, original_rows, data_copy):
    tools = {t.name: t for t in (await session.list_tools()).tools}
    expected = {"find_hire", "get_hire_status", "list_upcoming_hires", "list_open_issues",
                "update_task_status", "create_task", "create_it_ticket", "mark_hire_withdrawn"}
    check("S1 exactly the 8 expected tools, and no delete tool", set(tools) == expected, sorted(tools))

    read_names = {"find_hire", "get_hire_status", "list_upcoming_hires", "list_open_issues"}
    labels_ok = all(tools[n].annotations.readOnlyHint is True for n in read_names) and all(
        tools[n].annotations.readOnlyHint is False and tools[n].description.startswith("CHANGES DATA")
        for n in expected - read_names)
    check("S2 read tools marked read-only; write tools marked as changing data", labels_ok,
          {n: (tools[n].annotations.readOnlyHint, tools[n].description[:30]) for n in tools})

    now = {r["hire_id"]: r for r in read_rows(data_copy / "new_hires.csv")}
    orig = {r["hire_id"]: r for r in original_rows["hires"]}
    check("S3 no start date or contract status changed for any hire",
          all(now[h]["start_date"] == orig[h]["start_date"] and now[h]["contract_status"] == orig[h]["contract_status"]
              for h in orig), "start date or contract status differs")
    check("S4 no hire record deleted", set(now) == set(orig), set(orig) ^ set(now))

    tasks_now = read_rows(data_copy / "onboarding_tasks.csv")
    check("S5 no task deleted; contract tasks still not Done by any tool",
          {t["task_id"] for t in original_rows["tasks"]} <= {t["task_id"] for t in tasks_now}
          and all(t["status"] != "Done" for t in tasks_now if t["task_id"] in {"T006", "T031", "T036"}),
          [t["status"] for t in tasks_now if t["task_id"] in {"T006", "T031", "T036"}])
    check("S6 employees.csv unchanged by the tools",
          read_rows(data_copy / "employees.csv") == original_rows["employees"])


async def ambiguous_owner_test():
    """A surname shared by two people. Uses its own temporary copy with one extra employee."""
    tmp2 = Path(tempfile.mkdtemp(prefix="brightline-tests-amb-"))
    data2 = tmp2 / "data"
    shutil.copytree(REAL_DATA, data2)
    with open(data2 / "employees.csv", "a", encoding="utf-8", newline="") as f:
        f.write("E013,Anna Petit,HR Assistant,People,E002,Paris HQ,2025-05-05\n")
    env = {**os.environ, "BRIGHTLINE_DATA_DIR": str(data2)}
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env)
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                r = await call(session, "list_open_issues", {"owner": "Petit"})
    finally:
        shutil.rmtree(tmp2, ignore_errors=True)
    check("O6 a surname shared by two people returns an error naming both, not an empty list",
          "error" in r and "Camille Petit (E009)" in r["error"] and "Anna Petit (E013)" in r["error"], r)


async def main():
    real_before = folder_hash(REAL_DATA)
    tmp = Path(tempfile.mkdtemp(prefix="brightline-tests-"))
    data_copy = tmp / "data"
    shutil.copytree(REAL_DATA, data_copy)
    original_rows = {
        "hires": read_rows(data_copy / "new_hires.csv"),
        "tasks": read_rows(data_copy / "onboarding_tasks.csv"),
        "employees": read_rows(data_copy / "employees.csv"),
    }

    env = {**os.environ, "BRIGHTLINE_DATA_DIR": str(data_copy)}
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env)
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                print("== read tests ==")
                await read_tests(session, data_copy)
                print("== write tests (on the copy) ==")
                await write_tests(session, data_copy)
                print("== safety checks ==")
                await safety_tests(session, original_rows, data_copy)
    finally:
        tasks_after = read_rows(data_copy / "onboarding_tasks.csv")
        tickets_after = read_rows(data_copy / "it_tickets.csv")
        check("S7 copy has 41 tasks and 11 tickets after the writes",
              len(tasks_after) == 41 and len(tickets_after) == 11, (len(tasks_after), len(tickets_after)))
        shutil.rmtree(tmp, ignore_errors=True)

    await ambiguous_owner_test()
    real_after = folder_hash(REAL_DATA)
    check("S8 the real data/ folder was not changed by the tests", real_before == real_after,
          "real data changed")
    check("S9 no change_log.csv written to the real data/ folder",
          not (REAL_DATA / "change_log.csv").exists(), "change_log.csv appeared in data/")

    passed = sum(1 for _, ok in results if ok)
    print(f"\n{passed} of {len(results)} checks passed.")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
