# mock.json

A complete, working file: [`example_mock.json`](example_mock.json) (Odoo 19, Sales). Activities, contacts, filters, names of standard screens, and what can't be shown: [`recipes.md`](recipes.md).
`context` on a step is passed to its screen, such as `{"search_default_<filter>": 1}`.

## The agreement

| Key | Content |
|---|---|
| `title`, `summary`, `solution` | Name, then two short paragraphs of 3 to 6 sentences that open the first page, also in the customer copy, so in business words. `summary` is the business need: what happens today, why that is a problem, what the company wants. `solution`: what Odoo will do, who does what, and what stays as it is |
| `department` | `QS` or `MMC`, as picked at the start. Never in the customer copy |
| `version`, `kind` | `"19.0"`; `customer module`, `POC`, or `no module` when settings and Studio cover everything |
| `approved`, `revision`, `revisions` | Date the consultant approved, number, list of changes |
| `criteria` | `id` (AC-01), `in_case` (the situation and what somebody does), `should` (what should happen), `should_not` (what should not happen), each in whole sentences; `check` (`auto`, `flow`, `manual`), not shown on the page; `technical: true` keeps it out of the customer copy; `no_screen`: why no step shows it. Older mocks have `given`, `when`, `then`, `must_not`: they still build, but write new and changed criteria in the new form |
| `decisions` | The interview, never in the customer copy. Kept in the file and in the text for the developer's Claude; the page shows only what is `open`, under Open questions: `{"area", "question", "answer"}`, `{"area", "skip": "reason"}` or `{"area", "open": "question"}`. Every area of [`questions.md`](questions.md) at least once |
| `design_review` | `{"date", "verdict", "findings": [{"finding", "outcome"}]}`: what the reviewer of [`design_reviewer.md`](design_reviewer.md) said and what you did with it. `verdict`: `good`, `changed`, or `not possible: <reason>`. Never in the customer copy |
| `links` | Address of the published developer page |
| `not_applicable`, `out_of_scope` | Lists of short sentences |
| `technical` | Never in the customer copy. The page shows `standard`, `access`, `undo` and `questions`; the rest is only in the text for the developer's Claude. Lists: `standard`, `studio` (`{"type", "what"}`, type: `approval`, `automation`, and for QS also `field`, `view`, `model`, `report`; an `automation` also has `actions`, a list of what it runs by its name in Odoo, such as `["Update Record", "Create Activity"]`; never `Execute Code` for MMC, and of a combined action every action in it), `why_module` (QS with a module: what Studio can't do), `fields` (`model`, final `name`, `label`, `type`, `note`), `models`, `access`, `logic`, `undo`, `data`, `questions` |

## What the solution adds

| Key | Content |
|---|---|
| `modules` | Apps that must be installed |
| `models` | `{"model": "x_request", "label": "…", "instead_of": "…"}`: new models, `x_` names. `instead_of`: the standard document that comes closest, and why it is not enough ([`standard_first.md`](standard_first.md)) |
| `fields` | `model`, `name` (`x_…`), `label`, `type`, `help`, `selection` (`[["a", "A"]]`), `relation`, `relation_field`, `required` |
| `views` | `{"inherit": "<xmlid>", "arch": …}` to extend, `{"model", "type", "arch"}` for a new one. Write `<list>`; 17.0 is converted |
| `menus` | `{"name", "parent": "<menu xmlid>", "action": "<key>"}` |
| `highlight_buttons`, `highlight_fields` | Outlined as additions. Fields in `fields` always are: a new table gets one frame, a new column in an existing table only its header |

## What is shown

| Key | Content |
|---|---|
| `apps` | Root menu xmlids. Other apps are left out; menus of these apps that have no action answer "not part of the mock" |
| `actions` | `"key": {"xmlid": …}` or `{"name", "model"}`, plus `views` (`list`, `kanban`, `form`), `view_ids` (`{"form": "<xmlid>"}`), `target: "new"` for a popup, `domain`, `context`, `app` |
| `records` | `{"model": [{…}]}`, in the order needed. A many2one is a name (created if missing), a one2many a list of objects, a many2many a list of names. `_key` names a record without a usable name |
| `user`, `company`, `today` | Invented names; the date used by `today()` |
| `currency` | Code such as `"AED"`; without it the currency of this database. Never create or change a company for this |
| `steps` | See below |

A step: `title`, `text`, `criteria`, `action`, and one of `record` (name), `new: true`, or `view` (`list`, `kanban`).
`data` changes sample records first: `[{"model", "record", "values"}]`; every step starts again from `records`.
`do` lists what the reader does, in order, each with an optional `then` (text shown after):
`{"click": at}`, `{"fill": at, "value": …}`, `{"pick": at, "value": …}` (choice lists).
`notes`: `{"at", "text", "technical"}`, at most 2 or 3 a step.

**The guide**, a panel beside the screen, tells a reader who was not in the meeting what is going on. It shows `text`, the `do` list with each `then`, and:

| Key of a step | Content |
|---|---|
| `case` | One to three words. Steps that follow one example share it and stand next to each other: `"Over the limit"`. The bar groups its dots by it; at most seven |
| `ending` | Only for steps that are alternatives, not a sequence: `"Approved"`, `"Refused"`. The panel links them |
| `who` | The role that acts, as the customer names it: `"Buyer"`, `"CFO"`. From the criteria; not agreed there: ask, don't guess |
| `about` | The document and what matters of it: `"P00032 · 12,000 AED"`. Without it: the `record` |
| `why` | The rule behind the result, in one or two sentences, with the sum when there is one. Shown when the step is done, so it may give the result away |

An entry of `do` takes `say`: what to do, with the words on the screen (`"Press Confirm Order"`). Don't repeat `text` in `why`, and don't tell the result in `text`.

`at` is `field:<name>`, `button:<method>`, `tab:<label>`, `record:<text in the row or card>`, `text:<label>` or a CSS selector.

## How it behaves

Expressions look like JavaScript but are read by our own small interpreter, so an expression cannot run other code: values, `.field`,
`+ - * / %`, comparisons, `&& || ! ??`, `a ? b : c`, `?.`, arrow functions, and the usual text, list and number methods (`filter`, `map`, `find`,
`reduce`, `includes`, `slice`, `toFixed`, `Math.round` …). No assignments, statements, `new` or `Date`. `r` is the record (`r.partner_id.name`, `r.order_line`), `parent` the record a popup was opened
from. Helpers: `sum(rows, "field")`, `money(n)`, `today()`, `next()`, `records("model")`.

| Key | Content |
|---|---|
| `defaults` | `{"model": {"field": value}}` for new records; `"=…"` is an expression |
| `wizard_defaults` | The same for a popup, with `parent` |
| `compute` | `{"model": {"field": "expression"}}`: recomputed on every change, lines before their document |
| `onchange` | `{"model": {"changed field": {"field": "expression"}}}` |
| `buttons` | Rules by `model` and `method`; the first whose `when` is true applies |
| `answers` | Fixed reply for a server call: `{"model.method": …}` |

A button rule: `error` (text with `${…}`), `set`, `set_parent`, `create` (`{"model", "values"}`), `open` (action key, with
`record` for an existing one), `notify`, `close: true`. Method `save` with an `error` refuses a save.
In `set` and in a step's `data`, a list of objects or names replaces the lines that were there. `record` is the name of a sample record (`"P00022"`) or an
expression (`"r.name"`). After a `set` the form shows the new values by itself, also with a `notify`.

Reply for the dashboard above the purchase list in 19.0 (another version: read `retrieve_dashboard` in `purchase`, the shape differs). Use figures that fit the records:

```json
"answers": {"purchase.order.retrieve_dashboard": {"global": {"draft": {"all": 3, "priority": 0}, "sent": {"all": 0, "priority": 0}, "late": {"all": 0, "priority": 0}, "not_acknowledged": {"all": 0, "priority": 0}, "late_receipt": {"all": 0, "priority": 0}, "days_to_order": 2}, "my": {"draft": {"all": 3, "priority": 0}, "sent": {"all": 0, "priority": 0}, "late": {"all": 0, "priority": 0}, "not_acknowledged": {"all": 0, "priority": 0}, "late_receipt": {"all": 0, "priority": 0}, "days_to_order": 2}, "days_to_purchase": 3}}
```

## Problems

| Message | Fix |
|---|---|
| `BUTTON … has no rule` | Add it to `buttons`, also for standard buttons such as `action_confirm` |
| `UNANSWERED … model method` | Read that Python method and put a reply of the same shape in `answers` (dashboards do this) |
| `Odoo marks … as missing or invalid` | Give the field a value in `records` or `defaults` |
| `STEP 5, action 1: nothing found for …` | The line says what was open. The right screen: check `invisible` and `readonly` in the view. Another screen: an earlier action of that step did not do its work, so fix the first line of a step first |
| `… is rich text` | See "Clicking" in [`recipes.md`](recipes.md) |
| `the form did not open` | Everything else of that step follows from it |
| `no <model> "<name>"` | `record` must match a name in `records` |
| `EXPRESSION …` | Error in the expression, or something it does not support |
| `view …: … is not allowed`, `… not plain enough` | Views are plain markup. Labels and Odoo conditions (`invisible`, `domain`, `context`, `options` …) take any text without `` ` ``, `\` or `${`; every other attribute only letters, digits and `. , : ; / % # @ -`. `t-` expressions: no `[ ]`, assignments or functions, and only simple calls such as `includes()`; change them as a whole, not with `add` or `separator` |
| `answers: … may not be answered here` | Views always come from the database; change them under `views` |
| `CUSTOM PARTS of this database …` | Not an error. Ask the consultant whether the customer may see them; if not, hide them with a view |
| `ERROR …`, `STEP …` | A widget got a value of the wrong shape. Usually a field that needs a value, or a missing answer |

Seen on the screenshots:

- **A field cannot be edited**: its `readonly` depends on a computed flag. Set the flag (`product_updatable: true`).
- **An empty column or banner**: another field feeds it. Find it in the exported view, `_work/data.json` > `views`
  (in 20.0 the order line text is `label`).
- **Totals**: `tax_totals` is built from `amount_untaxed` and `amount_total`; compute both.
