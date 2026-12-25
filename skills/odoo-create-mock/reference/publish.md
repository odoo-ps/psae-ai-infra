# Publish a mock and log it

For the draft (SKILL.md, section 4), the recorded mock (section 8) and every later version (section 9).

## How

Look at the parameters of the tool you have, and use the first that fits. Being able to send only one page is never a reason not to publish:

1. **`publish_files`** (claude-artifacts connector): every file of `<slug> - developer/` at its own path.
2. **`Artifact` with a `files` parameter:** `file_path` is `index.html` of that folder, `files` holds the rest at their paths, `files/…`.
3. **`Artifact` without `files`**, or the files are refused: `file_path` is `mocks/<slug>/<slug> - developer page.html`, alone. It is the whole developer copy, with `mock.json`, Review and sticky notes inside.
   Publish it as it is: don't change it, and don't fold files together yourself.

Don't open, list or measure these files first: they hold what you wrote in `mock.json` and this skill's own page code, and the script that wrote them named them. Only when the tool refuses a file it has not seen you read, read it.

An address keeps the way it was first published where possible. When it changes, remove the files that the new way does not use.

## Which address

- **First time, no `links.developer` yet:** publish it as a **new, private** artifact titled `Mock: <title>`, and save its address
  in `mock.json` as `"links": {"developer": …}`. Don't ask; say in one line that the mock is saved privately in their claude.ai artifacts and
  that the screens come at the same address. If they don't want that, leave it out.
  Then allow Review, sticky notes and the history with `declare_capabilities`, or with the `capabilities` parameter of `Artifact` (once; later versions keep it). The rules let every account write
  only its own history, and the owner the updates: `{"comments": {"customAnchors": true}, "db": {"rules": [{"path": "history", "read": "view", "write": "self"}, {"path": "history/{self}", "read": "view", "write": "interact"}, {"path": "updates", "read": "view", "write": "owner"}]}, "user": {"scopes": ["profile"]}}`.
  This is complete: load no other guide for it, unless the tool refuses it.
  An older page without these rules: declare them before you publish the next version.
- **The page is still a draft** and the criteria changed: publish the new draft to the same address.
- **The page has recorded screens:** never publish a draft over it, colleagues may have it open. It changes only when the new screens are recorded.
- **No publishing tool at all, or it fails:** say which of the two, with the error it gave. The built-in tool needs a claude.ai login (`/login`), not an API key. Go on, and ask the consultant to download `<slug> - developer.zip` now from the Odoo.sh editor. It opens again like a finished one.
- **The screens are recorded:** the draft becomes the mock. Publish it to the address in `links.developer`, and take away files that are no longer in the folder. No address yet: publish it as
  under "First time", and **always** save the address, then build and record once more so the zip knows its page too. Later revisions go to the same address, so the link in the ticket stays right.

Never publish or send anything from `_work`: `live.html` there is only for the recorder and holds Odoo Enterprise code. Don't mention it as a result. Don't publish the customer copy either:
customers may not be able to open a link, and their notes belong in the file.

## Log it in the history

After every publish, also of a draft. The page keeps what was changed, when and by which account, from its first day. When the developer and the consultant disagree later, `odoo-mock-history` reads it from the link.
Reviews and answers log themselves; what **you** publish, you log, each time and right after publishing. Every message sends the whole conversation again, so use three:
the script of 1 in the same message as the publishing (the first time after it, together with the edit that saves the address, the edit first); then 2 alone; then 3 together with whatever comes next, such as the export.
Publishing failed: leave the entry, the script makes a new one next time.

1. `python3 .claude/skills/odoo-create-mock/scripts/history.py mocks/<slug>`, with `--review <id>` for each review it carries out, and `--why "<reason>"` last when it was asked in the conversation
   (one plain sentence, no names, no customer data). Before `--why`, add who publishes, when you can look it up: `--by <id>` from `db_whoami` and `--name "<name>"` from `db_profiles`, only letters, spaces, dots and hyphens. No such tool: leave them out, never guess. The script finds the changes itself: never write or shorten them yourself. `NOTHING CHANGED`: done.
2. Store `history-entry.json`, as it is, as a **new** document of the page's data: collection `updates`, with the id that the script printed (`c…`, the one key in the file) as its id. `db_write` with `set`, or `Artifact` with
   `write_db`, `db_op` `set` and the file as `file_path`. It needs no account id: only the owner of the page can write there. Never change or replace a document that is there.
   Refused, because the page belongs to somebody else: with `db_whoami`, `merge` the entry into `history/<that id>` instead (`db_get` it first for its version). Without that tool, it can't be logged. Don't try other ids.
3. `python3 .claude/skills/odoo-create-mock/scripts/history.py mocks/<slug> --done`, in this order. Only after storing worked: otherwise the next entry would miss this change.

No tool for it, or it fails: say once that this change is not in the history, and go on. `odoo-mock-history` shows such a gap.
