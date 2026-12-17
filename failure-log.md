# Failure log

What broke, why, and the fix. For each entry:
- **What happened:**
- **My guess at the cause (before the explanation):** To be added
- **Real cause:**
- **Fix:**
- **What it taught me about the concept:** To be added

---

## 1. `list_open_issues`: owner "IT" matched Camille Petit and returned empty lists
- **What happened:** In Claude Desktop, asking for open issues with owner "IT" returned empty lists. The empty lists looked like "nothing is open with IT". In fact five IT tickets were open.
- **My guess at the cause (before the explanation):** To be added
- **Real cause:** The owner filter was a substring check: any employee whose name contained the letters "it" matched. "Camille Petit" contains "it", so the filter became Camille Petit, who owns no tasks and no tickets. The tool also returned an empty list when the owner matched no one. An empty answer and "nothing is open" looked the same, so the mistake was hidden.
- **Fix:** Owner matching now runs in this order: an employee ID (exact); a department (exact, not case-sensitive); whole words from a name. Substring matching is gone. An owner that matches nobody, or more than one person, returns an error listing the valid options. The reply says what the owner matched. Tests O1 to O6 cover "IT", "Petit", an unknown owner, no owner, a partial name, and a surname shared by two people.
- **What it taught me about the concept:** To be added

## 2. `create_it_ticket`: a reworded duplicate was not caught
- **What happened:** A request worded differently from an open one was created without any warning. "Laptop for Clara" was accepted for H002, even though "Laptop request for new Account Executive" was already open for her.
- **My guess at the cause (before the explanation):** To be added
- **Real cause:** The duplicate check compares the text exactly (ignoring case and spaces). Two requests that mean the same thing but are worded differently are not the same text, so the check passes them. The check was designed to catch identical wording only, and the tool description did not say so.
- **Fix:** Fuzzy matching was not added, on purpose. Instead, the reply now lists the hire's other open tickets, and the tool description tells the coordinator to check `get_hire_status` for similar requests first. Tests W18 and W19 check that the reply lists the existing ticket and that a reworded request is created (a known limit). The limit is written in the README.
- **What it taught me about the concept:** To be added
