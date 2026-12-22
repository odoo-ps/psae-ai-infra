# Standard first

A mock proposes a solution, and the developer builds what it shows. So choose the solution as a good Odoo consultant would, before the
criteria: every part of the request goes on something Odoo already has, and only what is left over is new. This holds for a simple mock too.

1. Split the request into parts: who does what, which figures or documents it uses, where it is seen, what is set up, who is told.
2. For each part, find the app, document or setting that already does it. Look in the source of this version, `/home/odoo/src/odoo` and
   `/home/odoo/src/enterprise`, **in all apps and not only the one the request names**, also in apps that are not installed.
3. Read its form view and its models, and start from its real screens. Put the app in `modules`.
4. What is left over is new. Prefer, in this order: a setting, a field on an existing document, a new model.

| The request is about | Look at first | Don't invent |
|---|---|---|
| Limits and warnings: credit, budget, stock, expiry dates | The setting or warning of the app that owns the figure: credit limit on the contact, Budgets, reservation and forecast in Inventory, lots with expiry dates | A second total, or a copy of the figure as text or in a table of your own |
| Someone must agree first | The lightest that fits: the order approval setting of Purchase (one approval above an amount); Studio approval rules (a button, simple conditions); the **Approvals** app (several people, in order, refusals, a request of its own) | Approval lines, step counters, approvers as text |
| Checks, inspections, breakdowns | Quality, Maintenance, Repairs | A checklist model |
| Contracts, renewals, renting, discounts | Subscriptions, Rental, pricelists, Discount & Loyalty | A price or date field with its own logic |
| Bookings, shifts, customer questions | Appointments, Planning, Helpdesk | A calendar or ticket model |
| Files and signatures | Documents, Sign, attachments | A file field with its own status |
| Tell or remind someone, or do something at a moment | Activities, a message in the chatter, automation rules | A "notified" field |
| Who did what, and when | The chatter and tracked fields | A log table |
| Figures and overviews | The reports, pivots, filters and dashboards of that app | A model that stores totals |
| Settings that users change themselves | A setting or an existing configuration list. If there is none, a small new model is fine: real records instead of text, a filter (`domain` widget) for conditions | One field for each condition |

The table is a start, not the whole of Odoo, and no row is a preference. Let the request decide, look for what is not in it, and take the lightest that does the
job: a setting before an app, an app that is installed before a new one. Module names and what they can do differ per version: read the source.

A new model says what it replaces and why that was not enough, in `instead_of`. `build.py` refuses it otherwise. "Not found" is only an
answer after looking in all apps.

**Then have it reviewed** (SKILL.md, section 3), and **settle it with the consultant** in one `AskUserQuestion`, before the criteria. Describe each choice as people will
see it: what they open, what they press, and what is extra to build and maintain. The lightest that fits is the recommended one. Record it as a
`reuse` decision. In the mock, show the standard screens where the work happens.
