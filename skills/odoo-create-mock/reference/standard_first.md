# Standard first

A mock proposes a solution, and the developer builds what it shows. So choose the solution as a good Odoo consultant would, before the
criteria: every part of the request goes on something Odoo already has, and only what is left over is new.

**What the request names is decided.** A document, app or status that it names is what you build on, also when something lighter would do, and the moment it names is when it happens:

- "An approval request" is a request of its own, with its approvers and its answer: the Approvals app, not a status and buttons on the order. The same for "a ticket", "a task", "a purchase order".
- "Is triggered" or "automatically" means without an extra button.
- "The manager has to approve it" names no document. Then the choice is open: take it from the table below, and ask.

You think something lighter fits better: offer it as the second option of one question, with theirs first. Never ask, review or build as if it was agreed.

1. Split the request into parts: who does what, which figures or documents it uses, where it is seen, what is set up, who is told.
2. For each part, find the app, document or setting that already does it. Look in the source of this version, `/home/odoo/src/odoo` and
   `/home/odoo/src/enterprise`, **in all apps and not only the one the request names**, also in apps that are not installed.
3. Read its form view and its models, and start from its real screens. Put the app in `modules`.
4. What is left over is new. Prefer, in this order: a setting, a field on an existing document, a new model.
5. Decide how each new part is made. That depends on the department:

| | QS | MMC |
|---|---|---|
| May use of Studio | Everything: fields, views, models, reports, approval rules, automation rules | **Only approval rules, and automation rules with Odoo's ready-made actions** (update, create or duplicate a record, activity, email …) |
| Order of preference | A setting, then Studio, then a module | A setting, then an approval or automation rule, then a module |
| A new field, view, model or report | In Studio. A module only for what Studio can't do, with the reason in `technical.why_module` | Always in a module. Never propose Studio for it, also not as an alternative |
| Don't spend time on | Module design for a part that Studio covers | What Studio could do beyond the two kinds of rules |

**MMC and Execute Code:** no automation rule with *Execute Code*, also not as one of the actions in a combined rule. What needs it goes in a module. *Update Record* with *Compute* is allowed.

**What an automation rule can run differs per version** (it is called *Execute Code* in all of them). `build.py` refuses an action that the version does not have:

| Version | Actions |
|---|---|
| All, 17.0 to 20.0 | Update Record, Create Record, Execute Code, Send Webhook Notification, Create Activity, Add Followers, Remove Followers, Send SMS |
| 17.0 to 19.0 | Send Email (20.0: Send Message) |
| From 18.0 | Send WhatsApp |
| From 19.0 | Duplicate Record, AI, New Journal Entry |
| From 20.0 | Log Note, Request Signature |

Some need their app, such as WhatsApp, AI or Sign.

Nothing left for a module: `kind` is `no module`. Then `technical` needs only `standard`, `studio` and what is still open, and no criterion has the check `auto`, because there is no
code to test. The questions to the consultant stay the same: they are about the business, not about how it is built.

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
job and is still what the request names: a setting before an app, an app that is installed before a new one. Module names and what they can do differ per version: read the source.

A new model says what it replaces and why that was not enough, in `instead_of`. `build.py` refuses it otherwise. "Not found" is only an
answer after looking in all apps.

**Then have it reviewed** in the background (SKILL.md, section 3), and when it is back **settle it with the consultant** in one `AskUserQuestion`, before the criteria. Describe each choice as people will
see it: what they open, what they press, and what is extra to build and maintain. The lightest that fits is the recommended one. Record it as a
`reuse` decision. In the mock, show the standard screens where the work happens.
