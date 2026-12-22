# Questions

One question per `AskUserQuestion`, with 2 to 4 options taken from the case at hand, the recommended one first. Never ask what
the input, the code, the database or an earlier answer already settles: say what you took from it instead. "Depends on the
company" is an answer: it becomes a setting.

## Simple mock: business only

Ask what is open and would change a criterion, usually 3 to 6 questions.

1. **Problem**: what goes wrong today, who notices, how often?
2. **Main path**: who starts, what do they do, what do they get at the end?
3. **People**: who may do it, who approves, who only looks?
4. **Refusals**: what must not be possible, and what does the user read then? With which figures?
5. **Exceptions**: who may go past the rule, and is a reason kept?
6. **Undo**: what if it is cancelled, returned or was a mistake?
7. **Who is told**: does anybody need an email, an activity or a printed document?
8. **Success**: what does the customer check to say "yes, this is it"?
9. **Limits**: what is explicitly not part of this?

## Standard mock: in depth

A developer builds from this without asking again, so there is no maximum number of questions. The business questions above come
first (skip the ones a simple mock already answered), then **every area** below. Show where you are in the question's header or
first words ("Access, 4 of 12").

How to go deep:

- **Challenge first.** Before the areas, say in a few lines what is unclear, contradictory or already standard in the request, and
  settle that.
- **Follow the answer.** If an answer opens a new question, ask it before moving on. "The manager approves" opens: which manager,
  what if they are away, what if the amount changes afterwards, may they approve their own?
- **No vague words.** "Large order", "late", "the responsible person", "automatically" need a figure, a date, a field or a group.
- **Look before asking.** Read the standard view, method or setting concerned, and ask about what is really there: "Confirm is also
  called from the portal and from subscriptions: should the check run there too?"
- **Repeat per flow.** Several flows, or several documents: go through the areas for each.

| Area | Settle |
|---|---|
| `reuse` | A setting, a standard feature or a psae-internal module: enough, or close enough to build on? What exactly is missing? |
| `rule` | The exact rule or formula: which amounts (with or without tax, discount, draft or posted), which dates, rounding, "at" or "over" the limit, what counts when data is empty |
| `triggers` | On which action or status it runs, and every other way in: import, portal, website, automatic orders, batch actions, API, mobile. What happens when the document changes afterwards |
| `data` | Per new value: existing or new model, stored or computed, default, required, copied on duplicate, tracked in the chatter. New documents: number, statuses, who moves them on |
| `screens` | Where each field, button and column goes and who needs it, filters and group-bys, help text, exact message wording, printed documents and emails |
| `access` | Which group sees, creates, changes, approves and bypasses. Own records only? Portal users? Can people approve their own? Who stands in |
| `undo` | Cancel, reset to draft, return, credit note, delete, expiry: what is released, restored or kept. Two documents claiming the same thing |
| `company` | Settings and records per company, currency and rate date of compared figures, languages, warehouses |
| `volume` | Records per day, the largest document, actions on many at once: refuse all, or only the ones that fail? |
| `existing` | Value of existing records on the first day, documents already in progress, data to import |
| `connections` | Other apps that read or write the same data, other systems, scheduled actions, reports: what do they do with the new value, and what if they fail? |
| `unchanged` | Which orders, products, companies or users must behave exactly as standard, and how the feature is switched off |

**Then test the answers, before drafting the criteria:**

1. Work through one normal case and one edge case with real figures, and ask whether the outcome is right.
2. Try to break it: two people at once, the wrong order of steps, a change after approval, missing data. Ask about what is not settled.
3. Show the decisions in one short list and ask what is missing.

**Record** each answer in `decisions` as you go: `{"area", "question", "answer"}`, one or two lines each. An area that does not
apply gets `{"area", "skip": "reason"}`; the consultant agrees to a skip, you don't decide it alone. Nobody in the room knows
the answer: record `{"area", "open": "question"}`. `build.py` refuses a standard mock with an area missing.

If the consultant wants to stop early, list the areas left, say what each one risks, and record them as `open`.

`check` of each criterion: `auto` (logic, amounts, access: a test covers it), `flow` (done in the browser), `manual`
(someone looks: layout, wording, a print).
