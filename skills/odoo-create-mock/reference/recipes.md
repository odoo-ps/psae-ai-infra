# Recipes: what a mock can show, and how

Read this with [`mock_json.md`](mock_json.md) and [`example_mock.json`](example_mock.json), and write `mock.json` from the three. **Don't read the scripts to find out how something behaves: it is here.**
The recipes were recorded on Odoo 19.0. Look in Odoo's source only for the view or field you still need, with one narrow search.

## What it can't show

| Not possible | Show instead |
|---|---|
| Anything in the chatter: messages, tracked changes, activities, followers. It is **always empty** | An activity: the recipe below. A logged change or message: `no_screen` on its criterion, with the reason |
| An email being sent | `notify` on the button, and what the email says in a criterion with `no_screen` |
| Something that runs by itself: automation rule, scheduled action, online payment or signature | The button that starts it does the result in its rule; or a step that begins with the result in `data` |
| Pivot, graph, calendar, Gantt, dashboards, website, portal, printed documents | A criterion with `no_screen` |
| Access rights: every user may do everything here | A step per role with its own `who`; hide a button with `invisible` on a field; a refusal with `error` |

**Every step starts again from `records`.** What an earlier step did is gone: put it in `data` of the next one, such as `{"state": "sale"}`. Archived records (`"active": false`) are not in lists.

## Clicking

| To do | Write |
|---|---|
| Choose from a list of records | `{"pick": "field:partner_id", "value": "<the name as the list shows it>"}` |
| Only open that list, to show who is in it | `{"click": ".o_field_widget[name=\"x_contact_id\"] input"}` |
| Type in a rich text field (`html`, such as the description of an approval request) | Not possible. Give it its value in `records`, in `data` of the step or in `values` of the button that creates it, and let the step show it filled in |
| Save the form | `{"click": ".o_form_button_save"}` |
| Back to the list | `{"click": ".breadcrumb-item a"}`. The list keeps what the step did |
| Open a row | `{"click": "record:<text in the row>"}` |
| Open the filters, then choose one | `{"click": ".o_searchview_dropdown_toggler"}`, `{"click": "text:<filter>"}`. The menu stays open over the list: prefer the next line |
| Begin with a filter or group on | On the step: `"context": {"search_default_<name of the filter>": 1}` |

## A person at a customer

`_key` names the record in this file; `display_name` is what Odoo shows, and what `pick` needs:

```json
"res.partner": [
  {"name": "Harbour Fitouts", "parent_id": false, "type": "contact"},
  {"_key": "Omar Haddad", "name": "Omar Haddad", "display_name": "Harbour Fitouts, Omar Haddad", "parent_id": "Harbour Fitouts", "type": "contact"}]
```

A `domain` on the field works. But a record that doesn't mention a field of the domain is let through, so write every field the domain uses on every record, also when it is `false`.
Empty a field when another one changes: `"onchange": {"sale.order": {"partner_id": {"x_contact_id": "false"}}}`.

## A new field on the form, in the list, in the search

Remember `optional="show"` in a list, and a filter's `name` for `search_default_`:

```json
"views": [
  {"inherit": "sale.view_order_form", "arch": "<data><field name=\"partner_id\" position=\"after\"><field name=\"x_contact_id\"/></field></data>"},
  {"inherit": "sale.sale_order_tree", "arch": "<data><field name=\"partner_id\" position=\"after\"><field name=\"x_contact_id\" optional=\"show\"/></field></data>"},
  {"inherit": "sale.view_sales_order_filter", "arch": "<data><field name=\"partner_id\" position=\"after\"><field name=\"x_contact_id\"/></field><xpath expr=\"//group\" position=\"before\"><separator/><filter name=\"no_contact\" string=\"No Contact\" domain=\"[('x_contact_id', '=', False)]\"/></xpath><filter name=\"customer\" position=\"after\"><filter name=\"group_contact\" string=\"Contact\" context=\"{'group_by': 'x_contact_id'}\"/></filter></data>"}]
```

## An activity for somebody

It shows in two places: the *Activities* column of the document's list, and Odoo's own list of activities. The button that causes it does both:

```json
"actions": {"activities": {"xmlid": "mail.mail_activity_action", "views": ["list", "form"]}},
"buttons": [
  {"model": "sale.order", "method": "action_confirm", "when": "!r.x_contact_id && r.user_id",
   "set": {"state": "sale", "activity_state": "today", "activity_summary": "Contact missing", "activity_type_id": "To-Do", "activity_type_icon": "fa-check"},
   "create": {"model": "mail.activity", "values": {"summary": "Contact missing", "activity_type_id": "To-Do", "user_id": "=r.user_id", "res_model": "sale.order", "res_name": "=r.name",
              "date_deadline": "=today()", "note": "<p>Ask the customer and fill it in.</p>", "active": true}}},
  {"model": "sale.order", "method": "action_confirm", "set": {"state": "sale"}},
  {"model": "mail.activity", "method": "action_done", "set": {"active": false}}]
```

- Same step: press the button, then *Back to the list*: the column shows it. `activity_state` is `overdue`, `today` or `planned`.
- Next step: `"action": "activities", "view": "list"`, with the activity as a sample record in `records`, because the step starts again. `button:action_done` on the row closes it, without opening it first: **the opened activity has no Done button**, and in 17.0 neither has the list (use the popup below). To read the note, open it with `record:<summary>`, in a step of its own.
- As a popup over the document: an action `{"name": "To-Do", "model": "mail.activity", "views": ["form"], "view_ids": {"form": "mail.mail_activity_view_form_popup"}, "target": "new"}`.

## A setting

The settings page always opens on one app. `module` is the `name` of its `<app>` in the settings view: `sale_management` (17.0 to 20.0), `account`, `purchase`, `stock`. Without it another app is open, and the setting is not on the screen:

```json
"actions": {"settings": {"xmlid": "sale.action_sale_config_settings", "views": ["form"]}},
"fields": [{"model": "res.config.settings", "name": "x_credit_block", "label": "Credit Limit Block", "type": "boolean"}],
"views": [{"inherit": "sale.res_config_settings_view_form", "arch": "<data><xpath expr=\"//block[@name='quotation_order_setting_container']\" position=\"inside\"><setting id=\"credit_block\" string=\"Credit Limit Block\" help=\"Refuse to confirm an order over the limit.\"><field name=\"x_credit_block\"/></setting></xpath></data>"}],
"steps": [{"action": "settings", "new": true, "context": {"module": "sale_management"},
           "do": [{"fill": ".o_searchview_input", "value": "Credit Limit", "say": "Search for Credit Limit"}]}]
```

The search brings a setting into view that is further down the page.

## Names of standard screens

Checked in 17.0, 18.0, 19.0 and 20.0, except where a version is given. No need to look these up:

| | Action | Form | List | Search | App (`apps`) |
|---|---|---|---|---|---|
| Quotations | `sale.action_quotations_with_onboarding` | `sale.view_order_form` | `sale.view_quotation_tree` | `sale.view_sales_order_filter` | `sale.sale_menu_root` |
| Sales orders | `sale.action_orders` | the same | `sale.sale_order_tree` | the same | the same |
| Requests for quotation | `purchase.purchase_rfq` | `purchase.purchase_order_form` | `purchase.purchase_order_kpis_tree` | `purchase.view_purchase_order_filter` | `purchase.menu_purchase_root` |
| Purchase orders | `purchase.purchase_form_action` | the same | `purchase.purchase_order_view_tree` | `purchase.purchase_order_view_search` | the same |
| Customer invoices | `account.action_move_out_invoice_type` | `account.view_move_form` | `account.view_out_invoice_tree` | `account.view_account_invoice_filter` | `accountant.menu_accounting` (17.0: `account_accountant.menu_accounting`; Invoicing only: `account.menu_finance`) |
| Vendor bills | `account.action_move_in_invoice_type` | the same | `account.view_in_invoice_tree` | the same | the same |
| Contacts | `contacts.action_contacts` | `base.view_partner_form` | `base.view_partner_tree` | `base.view_res_partner_filter` | `contacts.menu_contacts` |
| Transfers | `stock.action_picking_tree_all` | `stock.view_picking_form` | `stock.vpicktree` | `stock.view_picking_internal_search` | `stock.menu_stock_root` |
| Activities | `mail.mail_activity_action` | `mail.mail_activity_view_form` | `mail.mail_activity_view_tree` | | |

Lines, totals and defaults of a sales order: copy `defaults`, `compute` and `onchange` from the example.
