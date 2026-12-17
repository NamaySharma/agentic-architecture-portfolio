# Brightline fake data

All names, emails, places and records here are **invented**. They are not real people or real companies. Email addresses, if any are added later, must use the `.example` domain.

**Snapshot date:** 2026-12-17. "Overdue" always means "due date is before this date and the task is not Done".

## Files

| File | What one row is | Key | Links to |
|---|---|---|---|
| `employees.csv` | One current employee (sample of 12 of ~300) | `employee_id` | `manager_id` points to another employee |
| `new_hires.csv` | One person starting soon | `hire_id` | `manager_id` and `buddy_employee_id` point to employees |
| `onboarding_tasks.csv` | One onboarding task for one new hire | `task_id` | `hire_id` points to a new hire; `owner_employee_id` points to an employee |
| `it_tickets.csv` | One IT request | `ticket_id` | `hire_id` (blank if not about a new hire); `requester_employee_id` and `assigned_to_employee_id` point to employees |
| `onboarding_policy.md` | The rules the process must follow | - | Used to check due dates |

## Columns that matter most
- **Status values** in `onboarding_tasks.csv`: `Not started`, `In progress`, `Done`.
- **Contract status** in `new_hires.csv`: `Not sent`, `Awaiting signature`, `Signed`.
- **Ticket status** in `it_tickets.csv`: `Open`, `In progress`, `Resolved`.
- **Dates** are ISO format (`YYYY-MM-DD`), so they sort correctly in Excel and in code.

## How to open them
Each `.csv` file opens in Excel or Google Sheets. In PowerShell you can read one with `Import-Csv`, for example `Import-Csv data\new_hires.csv`.

## Scope
This is a small sample. It covers 4 new hires, 20 onboarding tasks and 7 IT tickets, enough to test the process map and the rules. It is not meant to match Brightline's real volume.
