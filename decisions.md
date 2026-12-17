# Decisions

One entry per decision, in my own words:
**I chose X over Y because…, and it cost me…**

Each entry also notes which decision number it links to in the [README](README.md#the-decisions-im-learning-to-make) (#1–#12).

The "My reason" lines are for you to fill in, in your own words. The notes under each one are what I recorded while building, so you can check them against what you think.

---

## Part 1: MCP server

### 1. One status tool instead of three small ones
- **Options:** one `get_hire_status` tool that returns everything about a hire, versus separate tools for tasks, tickets and readiness.
- **Trade-off:** one tool is fewer choices for the model and one place for the rules. It returns a larger reply each time.
- **Link:** #5 (a few broad tools or many narrow ones?)
- **My reason:**

### 2. IDs instead of names
- **Options:** tools take a hire ID (for example H002), versus tools that take a name.
- **Trade-off:** IDs are exact. Names can repeat, and "Clara" and "Klara" are close. The cost is one extra step: `find_hire` turns a name into an ID first.
- **Link:** #5
- **My reason:**

### 3. Separate `create_task` and `create_it_ticket`
- **Options:** one request tool that adds both a checklist item and an IT ticket, versus two tools.
- **Trade-off:** two tools keep the meaning clear. An IT ticket never changes the onboarding checklist, and a checklist item never goes to IT by accident. The cost is one more tool to approve.
- **Link:** #6 (read or write? what permissions?)
- **My reason:**

### 4. Policy as a resource, not a tool
- **Options:** the policy is a document the model can read (`brightline://policy/onboarding`), versus a tool that answers policy questions.
- **Trade-off:** a resource is read-only and cannot act. The model reads the rules and the code does the calculations. The cost is that the model must read the document, so the rules are not enforced by the document itself.
- **Link:** #4 (tool, resource or prompt?)
- **My reason:**

### 5. Calculations in the server, not the model
- **Options:** the server works out days past due, policy deadlines and ready or not, versus giving the model the raw dates and letting it calculate.
- **Trade-off:** the server gives the same answer every time and can be tested. The cost is that the rules must be written in code and kept in step with the policy.
- **Link:** #12 (how do I know it works?)
- **My reason:**

### 6. Read tools first, write tools last
- **Options:** build and test all read tools before any write tool, versus building one feature at a time across both.
- **Trade-off:** reads cannot change data, so a mistake costs nothing. Writes are built and tested on a copy of the data. The cost is that the write tools came last, so the order of the work was longer.
- **Link:** #6
- **My reason:**

### 7. Possible duplicates use name similarity plus job and manager
- **Options:** flag duplicates on name similarity alone, on name plus job and manager (chosen), or on every field including buddy and start date.
- **Trade-off:** on this data all three options flag the same pair (H002 and H006), so the choice is about the real world, not the test data. Name alone would flag any two people with similar names, even in different jobs. Requiring the same buddy and start date would also match H002 and H006 here, because they share both, but it would miss a real duplicate whose buddy or start date differs. The chosen rule sits between these: similar name, same job, same manager.
- **Link:** #12
- **My reason:**

### 8. Contract tasks are refused in code, not only by leaving out a tool
- **Options:** leave out any tool that can mark a contract done, versus let `update_task_status` run and check in code that the task is a contract task.
- **Trade-off:** leaving out a tool is the strongest guardrail, but a general status tool would offer a way round it. The code check stops that. The cost is that the check depends on the `category` column being correct.
- **Link:** #11 (how much freedom does the agent get?)
- **My reason:**
