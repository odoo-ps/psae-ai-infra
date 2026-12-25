# Questions

Up to 4 questions per `AskUserQuestion` when no answer changes another one, each with 2 to 4 options taken from the case at hand, the recommended one first. Never ask what
the input, the code, the database or an earlier answer already settles, nor what the standard app of the solution does by itself: say what you took from it instead. In Approvals, for example, the category
says who approves, how many and in which order, and approvers are told and find their requests there: ask who they are, not how that should work. "Depends on the
company" is an answer: it becomes a setting.

## Start with the business

Ask what is open and would change a criterion. These questions hold whatever the solution is, so ask them while the design review runs (SKILL.md, section 3).

1. **Problem**: what goes wrong today, who notices, how often?
2. **Main path**: who starts, what do they do, what do they get at the end?
3. **People**: who may do it, who approves, who only looks?
4. **Refusals**: what must not be possible, and what does the user read then? With which figures?
5. **Exceptions**: who may go past the rule, and is a reason kept?
6. **Undo**: what if it is cancelled, returned or was a mistake?
7. **Who is told**: does anybody need an email, an activity or a printed document?
8. **Success**: what does the customer check to say "yes, this is it"?
9. **Limits**: what is explicitly not part of this?

## Then go in depth

Every question is one that a **functional consultant can answer** from knowing the customer and Odoo as a user. No developer has to be
there. In depth means more situations, not more technology. There is no maximum number of questions. The business questions above come
first, then **every area** below. Show where you are in the question's header or first
words ("Access, 4 of 12").

**Ask about what people see and do, and work out the technical side yourself.** Never put these in a question: model, table, stored or
computed, onchange, ORM, method, API, cron, record rule, XML, inheritance. Test: would a consultant who has never opened the code know
the answer? If not, reword it or decide it yourself.

| You need to know | Don't ask | Ask |
|---|---|---|
| Stored or computed | "Should it be stored?" | "Will you filter, group or report on it?" |
| When it is recomputed | "Onchange or compute?" | "The customer's limit changes after the order was made. Should the order follow, or keep the old figure?" |
| Copied | "copy=False?" | "You duplicate the order. Is the approval still there on the copy?" |
| Ways in | "Is action_confirm called elsewhere?" | "Can orders also be confirmed by the customer online, or many at once from the list?" |
| Access groups | "Which res.groups?" | "Who may press it: any salesperson, the sales manager, somebody by name?" |
| Record rules | "A record rule per company?" | "May someone in Dubai see the ones of Abu Dhabi?" |
| Scheduled job | "A cron?" | "Should it happen by itself? When, and how often?" |
| Tracking | "tracking=True?" | "Must you be able to see later who changed it, and when?" |
| Migration | "Default for existing rows?" | "What should the orders you already have show on the first day?" |

What stays technical, you decide from the code and standard Odoo: names, types, where the logic goes, what to build on. Put it in
`technical`, and what only a developer can decide in `technical.questions`, so the developer finds it. Don't ask the consultant to
confirm it.

How to go deep:

- **Challenge first.** Before the areas, say in a few lines what is unclear, contradictory or already standard in the request, and
  settle that.
- **Follow the answer.** If an answer opens a new question, ask it before moving on. "The manager approves" opens: which manager,
  what if they are away, what if the amount changes afterwards, may they approve their own?
- **No vague words.** "Large order", "late", "the responsible person", "automatically" need a figure, a date, a field on the screen or a
  person's role.
- **Look before asking.** Read the standard screen, code or setting concerned, and translate what you find: "Customers can also confirm
  by signing online: should the check stop them there too?"
- **Repeat per flow.** Several flows, or several documents: go through the areas for each.

| Area | Settle, in the consultant's words |
|---|---|
| `reuse` | Here is what Odoo, a module you already have, or an internal module does today: is this request an extension of it, or something separate? What exactly is missing, and what must stay as it is? |
| `rule` | The exact rule, with an example in figures: with or without tax and discount, drafts counted or not, which date, "at" or "over" the limit, what if something is empty |
| `triggers` | At which moment it happens, and in which other ways people get there: online, import from Excel, many at once, automatic orders. What if the document changes afterwards |
| `data` | What people fill in, what fills itself, what is mandatory, what a new one starts with, what a duplicate keeps, whether changes must be traceable. New documents: numbering, statuses, who moves them on |
| `screens` | Where they expect each field and button, who needs to see it, what they search and group by, the exact words of messages, what appears on printed documents and emails |
| `access` | Who sees, creates, changes and approves. Only their own? May people approve their own? Who stands in |
| `undo` | Cancelled, returned, refunded, deleted, expired or done by mistake: what comes back and what stays |
| `company` | Several companies, currencies, languages or warehouses: same rule everywhere? |
| `volume` | How many a day, how long the longest one is, and with many at once: stop all, or only the ones that fail? |
| `existing` | What the documents they already have show on the first day, and what must be brought in from elsewhere |
| `connections` | Which other teams, apps, reports or outside systems use this information, and what they need from the change |
| `unchanged` | Which orders, products, customers or users must keep working exactly as now, and whether it must be possible to switch it off |

**Then test the answers, before drafting the criteria:**

1. Work through one normal case and one edge case with real figures, and ask whether the outcome is right.
2. Try to break it: two people at once, the wrong order of steps, a change after approval, something left empty. Ask, as a situation, about
   what is not settled.
3. Show the decisions in one short list and ask what is missing.

**Record** each answer in `decisions` as you go: `{"area", "question", "answer"}`, one or two lines each. An area that does not
apply gets `{"area", "skip": "reason"}`; the consultant agrees to a skip, you don't decide it alone. The consultant doesn't know: don't
push, offer to ask the customer or the developer, and record `{"area", "open": "question"}`. `build.py` refuses a mock with an area missing.

If the consultant wants to stop early, list the areas left, say what each one risks, and record them as `open`.

`check` of each criterion, which you fill in yourself and the page does not show: `auto` (rules, amounts, access: a test covers it; not when `kind` is `no module`), `flow` (done in the browser), `manual`
(someone looks: layout, wording, a print).
