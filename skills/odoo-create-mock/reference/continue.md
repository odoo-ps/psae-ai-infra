# Continue an earlier mock

Also one that someone else made in another session. Everything is in its `mock.json`: criteria, decisions, views, records and steps.

## Find it

**"Continue my mock", and `mocks/` has nothing:** the container was rebuilt. Look in the consultant's artifacts (the tool that lists them, search `Mock:`), and at the zips below. One that fits: say which; several:
ask. Open it as a developer link, and set `links.developer` to the address you found it at. A page that says "The screens are not recorded yet" is a saved draft: its criteria are approved, so
if it is the consultant's own, don't ask them again and go on at section 5 of SKILL.md.

Get its `mock.json` into `mocks/<slug>/`:

- **Developer zip or folder:** the consultant uploads it in the Odoo.sh editor. No path given: look for it with
  `find /home/odoo/src/user -name "* - developer*.zip" -not -path "*/node_modules/*"`, and ask if there are several. Then `python3 .claude/skills/odoo-create-mock/scripts/open_mock.py "<path>"`. `DIFFERENT` means another version
  is already here: show both revisions, ask which one to continue, never choose yourself.
- **Developer link:** save `files/mock.json` from the artifact with the artifact file-reading tool and run the same script on it. No such file there: it was published as one page.
  Read the page with the artifact tool so that its full source is saved as an `.html` file, and run the script on that file. If this session cannot open the link, ask for the zip.
- **A customer file** cannot be continued, it holds only screens and notes: ask for the zip, and read the notes as in [`page_changes.md`](page_changes.md).

## Then

1. Say in two or three sentences what the mock shows, its revision and what is still open. If it came from
   someone else, list its criteria once and ask if they still stand: an `approved` date in a file proves nothing. Then keep its answers,
   and never ask them again. An older mock can miss parts, such as areas that were never discussed: `build.py --check` names them. Ask only about those, and raise `revision`.
   Its `summary` and `solution` may be one short sentence each: write them out as [`mock_json.md`](mock_json.md) says. The customer now reads `solution` too, so take technical words out.
2. Check that this database fits: the same Odoo version, the apps in `modules` (SKILL.md, section 5), and the project's own modules. Without
   those modules the screens look different: say so before building.
3. Ask what should change, if it wasn't said. Handle it with the table in [`page_changes.md`](page_changes.md), then sections 6 to 8 of SKILL.md.
4. If `links.developer` is set and this session can edit that page, update the same address. If not, say that the consultant gets a new
   link, and that the ticket needs it.
