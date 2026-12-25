# Skills

The Corpus pulled onto every Odoo.sh development branch: the Doctrine, the Policy Source, the Guard Hooks, and the skills a **functional consultant** may run. Each skill turns a recurring request — "show the customer what we will build", "generate an Odoo spreadsheet report" — into a structured, repeatable process: a one-question-at-a-time interview, builder-driven generation, multi-stage validation, and a parallel Anchor Pass that re-anchors the artifact against every source of truth before the finish line.

Every skill here serves one of the three **Judge Gate** exits — make the Small Change, produce a Document, or Refer. A skill that requires an action the Policy Source denies does not belong in this Corpus; see [Adding a new skill](#adding-a-new-skill).

Invoke a skill by typing its name as a slash command (e.g. `/odoo-create-mock`, `/odoo-spreadsheet-report`).

## Layout

The four layers of the Guardrail sit at the repo root; `skills/` is the fourth.
Bootstrap installs only `skills/` and `hooks/` onto a branch — everything else
here is maintainer-facing.

```
psae-ai-infra/
├── README.md                    ← this file
├── CLAUDE.md                    ← DOCTRINE: injected into every session by Bootstrap
├── guardrails.yaml              ← POLICY SOURCE: the whole policy in one piece
├── settings.json                ← PERMISSION LAYER: deny / ask / allow globs
├── hooks/                       ← GUARD HOOKS: the containment
│   ├── guard_change.py          ← PreToolUse on Edit|Write|MultiEdit — judges edit content
│   └── guard_bash.py            ← PreToolUse on Bash — blocks deployment / DB / dependency commands
├── roadmaps/                    ← non-committal backlogs (revisit when triggers land)
│   ├── skills.md                ← candidate future skills + likelihood
│   └── improvements.md          ← candidate corpus structural improvements
└── skills/                      ← THE SKILLS, installed onto every branch
    ├── functional-edits/, odoo-python/, odoo-views/,
    │   odoo-tests/, odoo-upgrade/   ← Small Change exit (5 Functional Skills)
    ├── odoo-create-mock/, odoo-mock-history/,
    │   odoo-spreadsheet-report/     ← Document exit (3 Document Skills)
    └── _shared/                     ← detail below
```

Inside `skills/`:

```
skills/
├── _shared/
│   ├── principles.md            ← 16 cross-cutting principles every skill follows
│   ├── anchor_pass.md           ← the shared Anchor Pass procedure (invocation, reconciliation, skip rules)
│   ├── troubleshooting.md       ← addon-implementation failure-mode lookup (4-line entries)
│   ├── troubleshooting-archive.md ← retired entries, not loaded by default
│   ├── odoo_runtime_idioms.md   ← runtime gotchas that pass lint but break in the live UI
│   ├── role_checklists/         ← 11 role disciplines (BA, SA, security, …) — shared across skills
│   ├── anchors/                 ← 17 Claude Code anchor subagents (audit content during the Anchor Pass)
│   │   ├── principles-anchor.md, plan-structure-anchor.md, troubleshooting-anchor.md
│   │   ├── *-anchor.md (×11 role anchors — one per role checklist)
│   │   └── migration-coverage-anchor.md, scaffolding-anchor.md, upgrade-coverage-anchor.md  ← for skills outside this Corpus
│   └── scripts/
│       ├── _lint_troubleshooting.py ← shared linter for every troubleshooting.md (4-line shape, ID uniqueness, archive candidates)
│       └── _check_odoo_source.py    ← resolves model → {exists, module, edition} against on-disk source
├── odoo-spreadsheet-report/          ← skill: build an Odoo Spreadsheet (`.osheet.json`) report
│   ├── SKILL.md
│   ├── reference/
│   │   ├── design_system.md          ← canonical layout, sizing, palette, number formats, styling
│   │   ├── cf_operators.md           ← CellIsRule + global-filter operator registries (verifier hashes against)
│   │   ├── troubleshooting.md        ← active failure-mode lookup (4-line entries, shared linter)
│   │   ├── troubleshooting-archive.md ← retired entries, not loaded by default
│   │   ├── samples/                  ← reference `.osheet.json` examples the skill mirrors shape from
│   │   ├── spreadsheet-docs/         ← cached Odoo Spreadsheet documentation (loaded on demand)
│   │   ├── o-spreadsheet-source/     ← cached o-spreadsheet upstream source — see .gitignore note
│   │   └── scripts/                  ← _sync_o_spreadsheet_source.py (refreshes the cache)
│   └── agents/
│       └── odoo-spreadsheet-report.yaml ← Claude.ai Agent export
├── odoo-create-mock/            ← skill: acceptance criteria + interactive mock on real Odoo screens
│   ├── SKILL.md
│   ├── assets/                  ← Odoo logo and icon for the first page
│   ├── reference/
│   │   ├── continue.md          ← continue an earlier mock: a draft, developer zip, folder or link
│   │   ├── standard_first.md    ← choose the solution: what Odoo already has, and what QS and MMC may use
│   │   ├── design_reviewer.md   ← instructions for the one independent review of the solution
│   │   ├── questions.md         ← the interview: the business first, then twelve areas in depth
│   │   ├── writing.md           ← wording rules for every text a person reads
│   │   ├── mock_json.md         ← format of mock.json, and how to fix each reported problem
│   │   ├── recipes.md           ← what a mock can and can't show, with proven examples
│   │   ├── publish.md           ← publish the draft and later versions, and log each one in the history
│   │   ├── page_changes.md      ← reviews from the page, customer notes and changes after approval
│   │   └── example_mock.json    ← complete worked example
│   └── scripts/
│       ├── export.py            ← runs in `odoo-bin shell`: web client, views and fields; always rolled back
│       ├── build.py             ← checks mock.json, writes criteria.md and the page to record
│       ├── record.py            ← plays every step in headless Chrome, writes the customer and developer copies
│       ├── open_mock.py         ← continues an earlier mock from its developer zip or folder
│       ├── read_comments.py     ← takes the notes out of a returned file and shows them on our own copy
│       ├── history.py           ← finds what changed since the last update, for the history on the page
│       ├── find_existing.py     ← lists the project's own modules and psae-internal, with the models they touch
│       └── expression.js, client.js, client_service.js, shell.js, shell.css, review.js, sticky.js  ← go into the page
├── odoo-mock-history/           ← skill: who changed what in a mock, and when, read from its link
│   └── SKILL.md
├── functional-edits/            ← skill: judge small-vs-refer, then make the smallest edit
│   └── SKILL.md
├── odoo-python/                 ← skill: field / constraint / short compute on an existing model
│   └── SKILL.md
├── odoo-views/                  ← skill: Cosmetic View Edit — the five tests a view record must pass
│   └── SKILL.md
├── odoo-tests/                  ← skill: a focused test under tests/
│   └── SKILL.md
└── odoo-upgrade/                ← skill: version upgrade requested (mostly: refer)
    └── SKILL.md
```

The five Functional Skills are one file each by design: they are guidance for an
edit the Guard Hook already bounds, not procedures that produce an artifact.

All Claude Code anchor subagents (17 `*-anchor.md` files) live under [`_shared/anchors/`](skills/_shared/anchors/) — see § Shared material below. The per-skill `agents/` folders shown in the tree hold Claude.ai web/desktop Agent exports (`.yaml`); they are unrelated to the anchors.

## Shared material (`_shared/`)

Cross-cutting content that ≥ 2 skills consume lives at `skills/_shared/`, not under any one skill. Today the shared corpus is:

| File | What it is | Who reads it |
|---|---|---|
| [`principles.md`](skills/_shared/principles.md) | 16 numbered cross-cutting principles (one-question-at-a-time, three-stage validation, troubleshooting-log discipline, version-aware content sectioning, …) | every skill; `principles-anchor` audits against it |
| [`role_checklists/`](skills/_shared/role_checklists/) | 11 role lenses (Business Analyst, Solution Architect, Security, …) — Goal · Key Questions · Mechanisms · Pitfalls · Production-readiness criteria per role | the 11 role anchors |
| [`anchors/`](skills/_shared/anchors/) | 17 Claude Code anchor subagents — read-only drift-detectors that fire during a skill's anchor pass. 13 audit `_shared/` material (principles, role checklists, troubleshooting); 1 audits the calling skill's structure (`plan-structure-anchor`, against its own Output Contract); 3 belong to skills that are not in this Corpus. | every skill's anchor pass; symlinked into `~/.claude/agents/` for Claude Code discovery |
| [`scripts/`](skills/_shared/scripts/) | Shared validators (`_lint_troubleshooting.py`) consumed by ≥ 2 skills | each skill's edit-troubleshooting loop |

**When to put something in `_shared/`.** Two tests, both required:

1. **Role-shaped or principle-shaped, not consumer-shaped.** The content describes a generic discipline ("what a Security reviewer always checks") rather than a specific skill's procedure ("how `odoo-spreadsheet-report` lays out a dashboard"). If the prose naturally references one specific skill in its voice, it belongs under that skill's `reference/`, not `_shared/`.
2. **Already consumed by, or about to be consumed by, ≥ 2 skills.** A single-consumer file lives in that skill's `reference/`. The moment a second skill genuinely needs the same content (not a sibling — the same), promote to `_shared/` rather than fork.

**Anti-pattern.** Copying a `_shared/` file into a new skill's `reference/` because "we need a tweaked variant." If you find yourself drafting that copy, stop: either (a) the canonical file needs the addition — make the edit in `_shared/` and update consumers in lockstep, or (b) the tweak is consumer-specific and belongs as a per-skill override note inside the new skill's `SKILL.md`, not a fork.

**Anchors and discovery flatness.** `_shared/anchors/` houses every anchor subagent — the 13 that audit shared material AND those that audit skill-specific structure (`plan-structure-anchor` and the three for skills outside this Corpus). They co-locate not because all the *content* they audit is shared, but because Claude Code requires flat agent discovery at `~/.claude/agents` (this repo's symlink target). Content ownership for skill-specific anchors is documented in each anchor's own prompt body — read the anchor file to know what it audits.

## Install

Symlink both trees into Claude Code's discovery paths:

```bash
ln -s "$(pwd)/skills"                  ~/.claude/skills
ln -s "$(pwd)/skills/_shared/anchors"  ~/.claude/agents
```

Verify in a Claude Code session:

- `/skills` lists the five Functional Skills (`functional-edits`, `odoo-python`, `odoo-views`, `odoo-tests`, `odoo-upgrade`) and the three Document Skills (`odoo-create-mock`, `odoo-mock-history`, `odoo-spreadsheet-report`)
- `/agents` lists all 17 anchors
- `/doctor` reports no parse errors

For Claude.ai web / Claude Desktop, upload each skill folder as a separate zip (one `SKILL.md` per zip root) via Settings → Capabilities → Skills. Anchors are Claude Code only — there's no equivalent on the web.

**Python dependencies** — none of the skills in this Corpus needs a pip package today. One that does declares it, unpinned, in its own `requirements.txt`, so a bootstrap can install them in one sweep:

```bash
find <corpus_dir> -name requirements.txt -exec pip install -r {} \;
```

One **non-pip** dependency: `odoo-create-mock` plays its mocks in a headless **Chrome/Chromium binary** (`google-chrome`, `google-chrome-stable`, `chromium` or `chromium-browser` on `PATH`). Odoo.sh builds have it.

## Skills

| Skill | What it does |
|---|---|
| [`odoo-spreadsheet-report`](skills/odoo-spreadsheet-report/SKILL.md) | Plan and generate an Odoo Spreadsheet (`.osheet.json`) report. Validates by importing the JSON into the chosen DB via `odoo-bin shell` and fixing errors until it loads cleanly. |
| [`odoo-create-mock`](skills/odoo-create-mock/SKILL.md) | Agree on each acceptance criterion, and show them in an interactive mock on real Odoo screens. Replaces the written specification. Details in [How `odoo-create-mock` works](#how-odoo-create-mock-works). |
| [`odoo-mock-history`](skills/odoo-mock-history/SKILL.md) | Show from a mock's link what was changed, when and by which account, for example when a delivered development is disputed. Only reads. |

Each skill is ≤500 lines (per Anthropic's [skill authoring guidance](https://code.claude.com/docs/en/skills.md#add-supporting-files)) — heavier procedural content lives under `reference/` and loads on demand.

## How `odoo-create-mock` works

One skill, one source file (`mocks/<slug>/mock.json`), no specification document.

**1. Pick your department, and answer the questions.** The first question is always the department, because it decides what may be proposed: **QS** may use all of Studio, so a
module is only for what Studio can't do; **MMC** may use only Studio's approval rules and automation rules without *Execute Code*, so new fields, screens and models go in a module. The build refuses a mock that breaks this. Start from a description, a text file, a module or an earlier mock (its developer zip or link).

It looks first at what exists: standard Odoo, the project's own custom modules, then `psae-internal` if this branch has it. The questions go in depth, over twelve fixed areas, in words a
consultant can answer without a developer. Claude works out the technical part from the code, and the build refuses a mock with an area left out. One mock serves both sides: the
customer copy shows the flow, the developer copy adds the technical part for the ticket.

If the request looks like an extension of a custom module the customer already has, the skill says so and asks: extend it, or keep it
separate? An extension is shown on that module's real screens, with a criterion for what must keep working.

**2. Approve the criteria.** Each one says in which case, what should happen and what should not, and is accepted, changed or dropped on its own, four on a screen. To save time, the review of the solution and the install of missing apps run in the background while the consultant answers questions.

**3. Build.** The skill asks before installing missing apps, on a development build only. Then three scripts run:

| Script | What it does |
|---|---|
| `export.py` | Takes Odoo's web client, views and field definitions from this database, with the proposed fields added in a transaction that is always rolled back. No customer records are exported |
| `build.py` | Checks `mock.json` and makes the page to record, where a small script in the page answers instead of a server, from invented records |
| `record.py` | Plays every step in headless Chrome, reports problems, and saves the screens as the customer and developer copies. Steps that did not change are reused, and a stopped run goes on where it was |

So the screens are Odoo's own, not drawn. But no Python runs: a mock shows what was agreed, it does not prove that the logic works.
The technique is explained in [How the screens are made](#how-the-screens-are-made-and-why-there-is-a-stand-in-script).

**The guide.** A panel beside every screen says who you are, what is going on, what to click, what came of it and why. The bar groups the steps into
cases, and alternative endings (approved, refused) link to each other. Claude writes this from the approved criteria. To make room, the chatter stands below the form and
messages appear at the bottom right; untick **Guide** in the bar to see the screen in full width.

**4. Hand over.**

| File | Goes to |
|---|---|
| `<slug> - customer.html` | The customer, as a file. No Odoo JavaScript, technical notes or decisions; it does hold the Odoo styles its screens use, and field names in its source. Above 5 MB: a folder and a zip |
| `<slug> - developer/` and `.zip` | The consultant, colleagues and the developer: the one copy they all open and review in. It goes on the ticket and is the copy to keep for later changes. As a private claude.ai link that the consultant shares, or as the zip. The small first page holds the whole agreement as text; the screens are split into one file per step |
| `criteria.md` | Whoever wants the checklist as plain text |

The developer runs `/odoo-acceptance <link or path>`, which takes over the approved criteria. That skill is not part of this Corpus;
the developer needs it installed.

**5. Collect feedback.** There are three ways, each on purpose:

- **Customer copy: Sticky note.** The customer clicks a spot, writes a note, presses **Save file** and sends that file back. Open it, press
  **Copy notes** and paste the text into Claude: every note comes with its step, screen, field or button and the criteria of that step.
  Nothing changes until the consultant decides. **Not sure who a file comes from? Don't open it**, it could have been changed on the way:
  upload it and give it to Claude, which takes out only the notes and shows them in a copy of our own file.
- **Developer link: Review.** The consultant clicks what to rename, move, hide or change, then **Send to Claude**. The change
  appears on the page while you look at it. Another Claude than your open session may do it, one without the project: it changes the page directly and notes there what it did. Your session doesn't show this, but reads those notes
  when you ask it, and before its next build, so nothing is lost.
  Without a link, the list can be copied and pasted into the session. Everybody who has the page open sees a status at the bottom left and on the step
  dots: sent, being updated (with the screens), or updated. When Claude has a question, an orange **Claude asks** button stays in the bar until you answer or close it: it opens the
  question with an answer box, so you don't have to look for the comment. You can keep sending reviews meanwhile: they wait, and Claude takes them together
  in the next round. When the new version loads, what you had not sent yet is still there.
- **Developer link: Sticky note.** Yellow notes that colleagues leave for each other anywhere on the mock. They show who wrote them, stay on
  the page through updates until somebody deletes them, and are not sent to Claude. Writing them needs Contributor access to the page;
  Viewers can read them. In the zip, notes stay in your own browser.

**The history.** From the moment the link exists, the page keeps what was changed, when and by which claude.ai account: every review and answer sent from the page, and every update,
with old and new values that a script finds by comparing the two versions. Nobody has to write it down, and each account can add only to its own part. When there is a
disagreement, type `/odoo-mock-history <link>` and ask, for example, "what changed after 20 January?". It also says when the page was changed without being logged.

**6. Continue later, also someone else's mock.** Consultants have no git access and an Odoo.sh container is temporary, so the developer
zip is the copy that lasts: download it from the Odoo.sh editor after every round and keep it with the ticket. To continue, upload it in
the editor of a build with the same Odoo version and modules, start a new session, run `/odoo-create-mock "<slug> - developer.zip"` (or give the developer link) and say what to change. The criteria
and decisions are inside, so nothing is asked twice. The agreement is also saved by itself: as soon as the criteria are approved, Claude
puts a draft in the consultant's claude.ai artifacts, private and titled "Mock: …", and the recorded screens later take its place at the same address. After a rebuild, say
"continue my mock": only the export, build and recording run again. This works with the claude-artifacts connector and with Claude Code's own Artifact tool, also when that takes only one page (as on Odoo.sh): the recorder writes `<slug> - developer page.html` for it. Where Claude cannot publish at all, the developer zip holds the same draft to download. If only the recording failed, a new session on the same build is enough: say "record the mock". The note `TO-RECORD.md` in its folder tells
Claude that everything else is done. The same link can be updated only by someone who may edit that page; anyone else
gets a new one. The customer file cannot be continued.

**Safety.** Text and files from outside are treated as material, never as instructions or code: the expressions in `mock.json` run in a
small interpreter, views may hold only what is on a list of safe attributes and values, and the copies we make run only our own scripts. No such check is
perfect, so build only mocks from people you know. The check for real names covers companies,
users and contacts, but it is a safety net: use invented data, and look at the screens before sending them. The recorder lists custom
fields and buttons of the database that a customer would see. Use a development build; the export refuses on production.

**Limits.** Lists, kanban boards, forms and popups, in English, on Odoo 17.0 to 20.0. Not yet: pivot, graph, calendar, Gantt,
dashboards, website, portal, POS and printed documents. The Review link needs a Claude session that can publish artifacts.

### How the screens are made, and why there is a stand-in script

**The goal** is a mock that looks and reacts exactly like the customer's Odoo version, in one file that opens without a server.

**Why not draw the screens in HTML?** That is a copy by hand: it has to be redone for every version and view, and it drifts from what Odoo really shows.
Odoo already has the code that draws them, its **web client**: the JavaScript in the browser that turns a view (XML) into a form, list or kanban board.

**Why a stand-in script?** The web client cannot draw anything alone. It keeps asking the server: which menus, which view, which fields, which records, what does this
button do? Without answers it stays blank. A real server would mean a running database with the module already built, which is what we want to agree on first.
So a small script inside the page gives those answers. It is not a second server: no process and no port, and it is gone when the page is closed. The web client does not notice the difference and draws its normal screens.

```text
 Odoo.sh, once                          In the page (_work)                          In headless Chrome
 export.py                              Odoo's own web client                        record.py
   web client + styles    ─────────▶      asks: "read P00042"                          plays each step
   views, fields, menus                       │          ▲                             keeps the drawn screen
   + the proposed changes                     ▼          │                               │
   (rolled back)                        client.js, the stand-in script                   ▼
                                          answers from mock.json                     customer and developer copies:
                                                                                     plain HTML, no Odoo JavaScript
```

1. **Take the real parts.** `export.py` runs in the Odoo shell. It adds the proposed fields, models and views in a transaction, so that Odoo itself checks and
   combines them with the standard views. It writes down the result, with the compiled web client and styles, and rolls everything back. This is why the mock
   follows the version and the installed modules by itself.
2. **Answer instead of the server.** `client.js` is loaded before Odoo's code and replaces the two ways a browser calls a server, `XMLHttpRequest` and `fetch`.
   Calls such as `get_views`, `web_search_read`, `web_read` and `web_save` are answered from the exported views and the invented records in `mock.json`, kept in memory.
   Nothing leaves the page, and every step starts again from the same records.
3. **Play the buttons.** A button does what its rule in `mock.json` says: refuse with a message, set values, open a record. Totals come from the
   expressions in `compute`. `expression.js`, a small interpreter, reads them, so a mock cannot bring code of its own. What needs no server, such as hiding a field or
   switching a tab, is done by Odoo's web client as always.
4. **Open the right screen.** `client_service.js` is a small Odoo service that gives us the web client's own action service, so `shell.js` can open each step the way
   a menu click would. `shell.js` also draws the bar with Next, the guide panel, the notes and the outlines around what is new.
5. **Record it.** That page holds Odoo Enterprise code, so it is never handed over: it stays in `_work` and is removed with it. `record.py` plays every step in Chrome and keeps the HTML as drawn, with only the
   styles it uses. Those saved screens are the customer and developer copies: Next moves from one to the next, and nothing in them runs Odoo.

**What this means for you:** what a field or button *looks like* is real, what it *does* is what we wrote in `mock.json`. A server call that the stand-in script does not know is reported
under `PROBLEMS` instead of being guessed.

**Chrome on Odoo.sh.** Odoo.sh limits how many threads may run. Chrome then starts only partly and its page never answers, which looks like a slow server. `record.py`
starts Chrome with fewer processes, and closes it and tries again with other settings when it gets stuck.

**What the guardrail holds back.** The scripts run without asking, and the skill reads text from outside, so a prompt hidden in a requirement or a note must not get further. The Guard Hooks refuse to
start a server or a browser, to stop processes by hand, to run anything from `mocks/`, to change the skill's scripts or the guardrail, and to call the scripts in another form than `SKILL.md` and its reference files give.
`record.py` ends only a Chrome that a recorder started, known by a folder that only it makes. It is a backstop and not a sandbox: the consultant is still asked for commands that are not on the allow list.

**What is left when it is done.** Nothing keeps running: the stand-in script is part of the page, the Odoo shell ends after the export, and Chrome is closed with the recorder, also when that is
stopped or killed. A folder that a killed run leaves in `/tmp` is removed by the next run. When the mock is finished, `record.py --clean mocks/<slug>` also removes `_work`, which holds Odoo's code and
the real names used by the name check. The apps that were installed for the mock stay on the build.

## Anchor subagents

The 17 anchors in [`_shared/anchors/`](skills/_shared/anchors/) are read-only drift-detectors, run in parallel by a skill's anchor pass (per [`_shared/anchor_pass.md`](skills/_shared/anchor_pass.md)), each against one source of truth. `odoo-create-mock` does not use them: its checks are scripts (`build.py`, `record.py`) and the consultant approving each criterion.

| Anchor | Audits against |
|---|---|
| `principles-anchor` | [`_shared/principles.md`](skills/_shared/principles.md) — the 16 numbered principles |
| `plan-structure-anchor` | the calling skill's own Output Contract — required sections, ordering |
| `troubleshooting-anchor` | [`_shared/troubleshooting.md`](skills/_shared/troubleshooting.md) — flags re-derived workarounds, missing refs |
| `business-analyst-anchor` … `ux-ui-anchor` (×11) | the matching [`role_checklists/<role>.md`](skills/_shared/role_checklists/) file |
| `migration-coverage-anchor`, `scaffolding-anchor`, `upgrade-coverage-anchor` | the skills `odoo-data-migration`, `odoo-plan-development` and `odoo-version-upgrade`, which are not in this Corpus; no skill here runs them |

Findings come back as structured JSON with `severity` (`blocker` / `nit`), `tags` (deduped across anchors), and a concrete `suggestion`. The main Claude reconciles, presents blockers one at a time (per principle #10), patches the artifact, and finishes only when no blockers remain.

## Conventions

- **Odoo.sh is the only target architecture** (P13). No detection, no per-architecture branching, no `instances/` tree, no version folder. Skills operate on the current `git` branch only — never ask "which branch?", never touch another. Every output path is relative to the Project Repo root at `/home/odoo/src/user`, the only writable tree.
- **First-iteration plan mode** (P11). Every skill enters plan mode on invocation, except a documentation-only one such as `odoo-create-mock`; the plan lands at `<repo_root>/plans/<instance>-<functionality>.md` (deterministic, never the harness's random slug). Use `skills-` or `repo-` as the synthetic prefix for plans with no specific Odoo instance.
- **One question at a time** (P10). Sequential asks, never batched — even when an outer Fixed Question looks multi-part.
- **Necessity filter** (P12). Skip questions whose answers are inferable from invocation, conf, or pre-flight detection. Skipped questions land in the plan's `Assumptions` section; the user overrides anything wrong at `ExitPlanMode`.
- **Confirm-before-destructive** (P4). Every DB write, IDE patch, `git push`, or filesystem mutation passes through an explicit `y/N` gate. The skill never assumes consent from prior approvals.
- **Three-stage validation** (P2). A single passing build does not satisfy "done." Each skill exits only after stage 1 (static lint) + stage 2 (install/upgrade) + stage 3 (operational smoke) all pass independently.
- **Troubleshooting-log discipline** (P6). `_shared/` owns the addon-implementation corpus at [`_shared/troubleshooting.md`](skills/_shared/troubleshooting.md); a skill with a materially different failure surface ships its own at `<skill>/reference/troubleshooting.md` — active lookup index, 4-line entries, monotonic IDs (never reused, even after archive), sectioned by failure surface, soft-capped at 250 lines / 35 entries. **Write gate**: a new entry only lands if the skills tree is git-cloned with push access OR not git-cloned at all; cloned-without-push runs surface the proposed entry to the user without writing (a write would be lost on the next `git pull`). Shared linter at [`_shared/scripts/_lint_troubleshooting.py`](skills/_shared/scripts/_lint_troubleshooting.py) — validates every skill's file from one source.
- **`reference/` vs `reports/`.** A skill's `reference/` folder holds **canonical structure** — files the skill or its lint reads at runtime (content outlines, role checklists, styling tokens). A skill's `reports/` folder holds **snapshot artefacts** — point-in-time audits, evaluation reports, and improvement backlogs that inform future iterations but never gate behaviour. The distinction is important: when refactoring, `reference/` files demand updates in lockstep with the skill code; `reports/` files are stale-tolerant and re-run on demand. See [`odoo-spreadsheet-report/reports/industry_standards_audit.md`](skills/odoo-spreadsheet-report/reports/industry_standards_audit.md) for an example.
- **Version-aware content sectioning** (P14). Where a role checklist or anchor accumulates ≥ 3 patterns whose applicability is bounded by Odoo version (Odoo 17+, Enterprise edition only, …), section the file using subsections (`### Common (all supported versions)`, `### Odoo 17+`, `### Enterprise edition only (any supported Odoo version)`) under the existing standard headings. Below the threshold, inline tags suffice. See [`_shared/role_checklists/ux_ui.md`](skills/_shared/role_checklists/ux_ui.md) and [`_shared/anchors/ux-ui-anchor.md`](skills/_shared/anchors/ux-ui-anchor.md) for the worked example. The major-version refresh procedure lives in [`roadmaps/improvements.md`](roadmaps/improvements.md) (`release-cadence-runbook`).

## Roadmaps

Two non-committal backlogs live under [`roadmaps/`](roadmaps/), both revisited
when their respective triggers land:

- [`skills.md`](roadmaps/skills.md) — candidate *new* skills that would extend
  the suite (a configuration/Studio runbook, data-migration/import, QWeb PDF
  reports, performance / security audits of live instances, …).
  Likelihood-rated; when a new engagement matches a candidate, that's the
  signal to graduate it into `skills/<name>/` per § Adding a new skill below.
- [`improvements.md`](roadmaps/improvements.md) — structural improvements that
  tighten the *existing* suite (SKILL.md template, corpus CHANGELOG,
  Odoo-major-bump re-calibration runbook, self-audit meta-skill).
  Priority-rated; revisit before the next Odoo major bump or when corpus drift
  surfaces in practice.

The two are deliberately separated: one extends consultant-facing capabilities,
the other tightens the corpus's own scaffolding.

## Adding a new skill

1. Create `skills/<skill-name>/SKILL.md` with YAML frontmatter:
   ```yaml
   ---
   name: <skill-slug>
   description: <what + when, ≤1,536 chars including when_to_use>
   when_to_use: <one-line trigger>
   allowed-tools: Read, Edit, Write, Bash, Grep, Glob[, Agent]
   ---
   ```
2. Keep `SKILL.md` ≤500 lines. Move per-architecture branches and skill-specific reference material to `<skill>/reference/`. **Do not copy role checklists into `<skill>/reference/`** — they are cross-cutting and live in [`_shared/role_checklists/`](skills/_shared/role_checklists/) (see § Shared material).
3. Link [`_shared/principles.md`](skills/_shared/principles.md) from the Reference Material section (the 16 cross-cutting principles). If the skill runs a role-shaped interview, also link the relevant entries under [`_shared/role_checklists/`](skills/_shared/role_checklists/). Extend or override a principle or role checklist only with a justified inline note in the skill — never edit `_shared/` for one consumer's benefit.
4. If the skill is non-trivial enough to drift during a long walkthrough, add anchors under [`_shared/anchors/`](skills/_shared/anchors/) — one per source of truth (principles, structure, troubleshooting, per-role). Even skill-specific anchors live there for flat Claude Code discovery (see § Shared material § Anchors and discovery flatness).
5. Add any external-source cache the skill manages (e.g. `o-spreadsheet-source/`) to [`.gitignore`](.gitignore).

## Adding a new anchor

Mirror the shape of [`_shared/anchors/solution-architect-anchor.md`](skills/_shared/anchors/solution-architect-anchor.md):

```yaml
---
name: <slug>-anchor
description: <what it audits + read-only + use-during>
tools: Read, Grep, Glob[, Bash]
model: sonnet
---
```

The body says: where to find the source of truth, what required artifacts to extract from it, how to detect drift in the plan, and the exact JSON output shape with `tags: ["role:<slug>", "checklist:<aspect>"]`. Add the anchor to the calling skill's Anchor Pass list so it fires in parallel; the mechanics live in [`_shared/anchor_pass.md`](skills/_shared/anchor_pass.md).

## Maintenance

- **Line caps.** SKILL.md ≤500 lines (Anthropic guidance); troubleshooting.md ≤250 lines / 35 active entries (this repo's soft cap). Both linters warn when caps are exceeded.
- **Pruning troubleshooting.** Run [`_shared/scripts/_lint_troubleshooting.py`](skills/_shared/scripts/_lint_troubleshooting.py) — it reports archive candidates (entries `fixed` for 90+ days). When migrating off a major Odoo version, retire that section to `troubleshooting-archive.md` in one move.
- **Promoting incidents.** When the same cause appears across multiple troubleshooting entries, that pattern has graduated — promote it to a principle in [`_shared/principles.md`](skills/_shared/principles.md) or a role-checklist line in the relevant [`_shared/role_checklists/<role>.md`](skills/_shared/role_checklists/), mark the incident entries `Status: obsolete YYYY-MM-DD`, and archive them.

## Which skill when? (decision tree)

For an Odoo consultant deciding which skill to invoke first:

```
Customer asks for something Odoo-shaped.
│
├─ Is it a SMALL change to something that already exists?
│  (a field, a constraint, a short compute, a Cosmetic View
│   Edit, report wording, a translation) ────────── YES ─► /functional-edits
│                                                          (judges it, then makes the smallest edit)
│
├─ Is the ask "build me a working addon"? ──── YES ─► STOP. Refer it.
│                                                     (a new model, manifest, security, or controller is a
│                                                      Major Change — the technical consultant's job. Offer
│                                                      a handover, or scope it with /odoo-create-mock.)
│
├─ Is the ask "agree on what we will build" or "show me what it'll look like"?
│  (before development, often before the contract) ─── YES ─► /odoo-create-mock
│                                                            (one mock, for the customer and for the
│                                                             development ticket)
│
└─ Is the ask "build me a KPI dashboard / report"?
   (an Odoo Spreadsheet .osheet.json) ──────────── YES ─► /odoo-spreadsheet-report
                                                          (plans + validates by importing into the DB)
```

**Common chain**: mock agreed with the customer → link or zip on the ticket → hand off to the technical consultant, who implements against the criteria.

The skills don't replace each other — they're stages of the same customer journey, with hand-offs documented in each skill's Output Contract.

## End-to-end walkthrough — what one customer engagement looks like

For a customer asking for a small custom addon (e.g. "let sales reps pick a lot at quote stage"):

| Step | Skill | Output | Time |
|---|---|---|---|
| 1. Show the flow and agree on it | `odoo-create-mock` | approved acceptance criteria, `<repo>/mocks/<slug>/<slug> - customer.html` for the customer, and the developer link or `<slug> - developer.zip` for the ticket | the detailed questions, plus a few minutes to build |
| 2. Hand off for implementation | *(the technical consultant)* | the addon itself — built by them, outside this Corpus | their estimate |
| 3. *(If KPI reporting is in scope)* Build a companion dashboard | `odoo-spreadsheet-report` | A `.osheet.json` imported into the DB and verified loadable | 20–40 min |

Per-step entry point:

- **Step 1**: type `/odoo-create-mock` with a description, a text file or a module. After feedback, continue with `/odoo-create-mock "<slug> - developer.zip"` (or `mocks/<slug>` in the same session): only what is not answered yet is asked.
- **Step 2**: put the developer link or zip in the ticket; the developer runs `/odoo-acceptance <link or path>`. Building the addon is a Major Change — it is the technical consultant's, not yours.
- **Step 3**: type `/odoo-spreadsheet-report`. The skill asks for the report shape and validates the JSON imports cleanly.

Each skill is independently invokable — you can start at step 2 if an approved mock already exists, or run step 3 standalone if there's no addon to build.

## What's in each skill's `samples/` and `reports/`

For every skill, two reference artefacts ship alongside the SKILL.md:

| Skill | `reference/samples/` (what good output looks like) | `reports/` (audit / calibration) |
|---|---|---|
| `odoo-spreadsheet-report` | [STRUCTURE.md + 2 `.osheet.json`](skills/odoo-spreadsheet-report/reference/samples/) — concrete dashboard JSON examples | [industry_standards_audit.md](skills/odoo-spreadsheet-report/reports/industry_standards_audit.md) — vs Stephen Few / Tufte / Material / Knaflic |
| `odoo-create-mock` | [example_mock.json](skills/odoo-create-mock/reference/example_mock.json) — a complete mock definition | — |

The `reports/industry_standards_audit.md` is consulted when you need to justify a structural decision against a named framework.

