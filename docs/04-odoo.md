# 4. Odoo: publishing events and recording results

The Odoo side is the addon `odoo/odoo_solace_bridge/`. Its model code is in
`models/mrp_production.py`, its badge in `views/mrp_production_views.xml`, and its own README has the
full reference. It extends `mrp.production` and does two things:

1. **Publishes** an event when a Manufacturing Order is released, changed or cancelled.
2. **Records** the result that comes back, as a status badge, a chatter note and a pop-up.

## What is published, and when

Nothing is published while an order is in `draft`. The MES only needs to know about released orders.

| Odoo action | Published to | Notes |
|-------------|--------------|-------|
| First exit from draft | `…/ProductionOrder/Add` | The release event |
| Change to a watched field of a released order | `…/ProductionOrder/Update` | Watched: planned start, planned finish, quantity, BoM, state |
| Cancel of a released order | `…/ProductionOrder/Cancel` | Cancelling a draft publishes nothing; the MES never heard of it |

`write()` and `action_cancel()` are overridden to detect these. The hook compares a snapshot of the
order before and after the write, so re-saving an unchanged value publishes nothing. A cancel goes
through `action_cancel()` and is suppressed in `write()` through a context key, so it is not
published twice.

The payload is the raw order: Odoo's names and shapes, not B2MML. Its schemas are
`camunda/schemas/raw-odoo-productionorder.schema.json` and
`raw-odoo-productionorder-cancel.schema.json`.

## Installation

Copy `odoo/odoo_solace_bridge/` into the Odoo addons path, restart Odoo, update the apps list and install
**Solace Bridge**.

## Configuration

The module reads its settings from system parameters (Settings → Technical → System Parameters):

| Key | Example | Purpose |
|-----|---------|---------|
| `solace_bridge.rest_create_url` | `http://solace.example.com:9000/Odoo/v1/Manufacturing/ProductionOrder/Add` | Add topic |
| `solace_bridge.rest_update_url` | `…/ProductionOrder/Update` | Update topic |
| `solace_bridge.rest_cancel_url` | `…/ProductionOrder/Cancel` | Cancel topic |
| `solace_bridge.rest_username` | | Optional HTTP basic user |
| `solace_bridge.rest_password` | | Optional HTTP basic password |
| `solace_bridge.rest_timeout` | `5` | Seconds before a publish gives up (default 5) |

A write that spans many orders makes one HTTP call per changed order, inside the transaction. That
is adequate for the interactive use in this tutorial. A bulk process would need a queued publisher.

## Recording results

Camunda calls two methods through Odoo's JSON-RPC interface:

```python
solace_sync_result_by_name(name, status, error_message)   # @api.model, finds the MO by name
solace_sync_result(status, error_message)                 # on a record
```

`status` is one of the badge values:

| Value | Badge |
|-------|-------|
| `create_success`, `create_failure` | Create Success / Create Failure |
| `change_success`, `change_failure` | Change Success / Change Failure |
| `cancel_success`, `cancel_failure` | Cancel Success / Cancel Failure |

The status is always saved. When `error_message` is given, the method also:

- posts it to the order's **chatter** as a note, and
- sends a **pop-up** (a sticky notification) to each follower of the order.

The note and the pop-up are best effort: a failure in either is logged and cannot undo the status.

Two details are worth knowing:

- Odoo refuses to post a message for an author with no email address, and an integration user often
  has none. The method falls back to the OdooBot partner so the note is always posted.
- Pop-ups use the Odoo bus (`bus.bus._sendone`) with the `simple_notification` type.

## When Solace cannot be reached

A publish that fails does not block the user's save. `_solace_publish` catches the error, logs it, and
reports it on the same order through `solace_sync_result` with `create_failure`, `change_failure` or
`cancel_failure`. The user sees a badge, a note ("Could not publish the Add event to Solace
(the connection timed out). The Manufacturing Order was not sent to the MES.") and a pop-up, in the same click that
caused it. The 5-second default timeout bounds how long the screen waits.

## Next

[5. Camunda: connectors, templates and project layout](05-camunda-setup.md)
