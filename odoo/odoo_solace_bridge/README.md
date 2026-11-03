# Solace Bridge - Manufacturing Order Lifecycle Events

An Odoo 16 Community addon that publishes Manufacturing Order lifecycle events to a Solace PubSub+ REST
Messaging endpoint, and shows the result of the MES synchronization on the order.

Odoo Community has no built-in event trigger or webhook action, so the module overrides
`mrp.production` methods directly. The events are raw order data in Odoo's own field names. Shaping
them into any target data contract is left to the receiver.

## Events

An order publishes nothing while it is in draft.

| Odoo action | Event | System parameter holding the URL |
|-------------|-------|----------------------------------|
| An order first leaves draft | Add | `solace_bridge.rest_create_url` |
| A watched field changes on a released order, or the order is marked done | Update | `solace_bridge.rest_update_url` |
| A released order is cancelled | Cancel | `solace_bridge.rest_cancel_url` |

Watched fields: `date_planned_start`, `date_planned_finished`, `product_qty`, `bom_id`, `state`.

| State transition | Published |
|------------------|-----------|
| `draft` to any state except `draft` or `cancel` | Add |
| `draft` to `draft`, or `draft` to `cancel` | nothing |
| released to `cancel` | Cancel |
| released to anything else | Update |

An event is published only after the write succeeds, and only if a watched field actually changed.

### Overridden actions

`action_cancel()` and `button_mark_done()` do not reliably reach `write()` as a change to `state`, so
each is overridden to publish explicitly. Both pass the context key `solace_bridge_skip_write_hook`
to `write()`, so the same change is never published twice.

Other action buttons that change a watched field (Unreserve, Scrap, Unlock) are not covered.

## Payload

Add, Update and Cancel carry the same payload and differ only by destination:

```json
{
  "BODID": "6f0b1e0c-3f3a-4d0d-9f4e-0d9a5e8b7c11",
  "workOrders": [{
    "id": "WH/MO/00057",
    "odoo_id": 57,
    "display_name": "WH/MO/00057",
    "date_planned_start": "2026-01-01 08:00:00",
    "date_planned_finished": "2026-01-01 16:00:00",
    "product_qty": 10.0,
    "bom_id": [12, "Widget"],
    "state": "confirmed"
  }]
}
```

- `BODID` is a new UUID for each event. It is generated at the source so a retry or redelivery
  downstream carries the same BODID as the original.
- `id` is the order reference. `odoo_id` is the internal database id, which lets a receiver address
  this exact record when writing a result back.
- Dates are Odoo's UTC datetime strings, unchanged (no `T`, no `Z`). The receiver converts them to
  ISO 8601.
- The dates are the planned start and finish. No actual execution data exists when an order is
  released or changed.
- The payload is current state, not a difference from the previous state.

## Install

1. Copy `odoo_solace_bridge/` into the Odoo addons path.
2. Restart Odoo, then update the apps list (Settings → Apps → Update Apps List).
3. Install **Solace Bridge** from Apps.

## Configure

Create these in Settings → Technical → Parameters → System Parameters:

| Key | Value | Required |
|-----|-------|----------|
| `solace_bridge.rest_create_url` | Solace REST URL for the Add topic, e.g. `http://solace.example.com:9000/Odoo/v1/Manufacturing/ProductionOrder/Add` | For Add |
| `solace_bridge.rest_update_url` | URL for the Update topic | For Update |
| `solace_bridge.rest_cancel_url` | URL for the Cancel topic | For Cancel |
| `solace_bridge.rest_username` | Solace client username | No |
| `solace_bridge.rest_password` | Solace client password | No |
| `solace_bridge.rest_timeout` | Request timeout in seconds (default `5`) | No |

If a URL is not set, the module logs a warning and skips that publish. System parameters are visible
to any user with Settings access, so do not store production credentials in them.

## Publish failures

A failed publish (timeout, connection error or non-2xx response) never blocks the user's save. It is
logged, and reported on the order the same way an MES failure is: the sync status becomes
`create_failure`, `change_failure` or `cancel_failure`, a note is posted to the chatter, and a
notification is sent to each follower.

The module does not retry or queue failed publishes. Delivery after the event reaches Solace is the
broker's responsibility. For guaranteed publication from Odoo itself, add an outbox processed by a
scheduled action, or a queue such as the OCA `queue_job` module.

## Sync status

`solace_sync_status` is a read-only selection field on `mrp.production`, shown as a badge in the
header of the Manufacturing Order form (green for success, red for failure):

`create_success`, `create_failure`, `change_success`, `change_failure`, `cancel_success`,
`cancel_failure`

It is blank until a sync has been attempted. Its labels are plain Create/Change/Cancel wording for
ERP users.

### Recording a result

Two methods set the status, for use by an external system through Odoo's JSON-RPC interface:

```python
env['mrp.production'].solace_sync_result_by_name(name, status, error_message=False)
order.solace_sync_result(status, error_message=False)
```

`solace_sync_result_by_name` finds the order by name, logs a warning and returns `False` if there is
none. Both always save the status. When `error_message` is given they also:

- post it to the order's chatter as a note, authored by the integration user, or by OdooBot when
  that user has no email address (Odoo does not post messages for authors without one), and
- send a sticky notification to each follower of the order.

The note and the notification are best effort: a failure in either is logged and does not undo the
status.

To try it without the rest of the pipeline, POST this to `http://<odoo-host>:8069/jsonrpc` with
`Content-Type: application/json`:

```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "<database>", "<uid>", "<password or API key>",
      "mrp.production", "solace_sync_result_by_name",
      ["WH/MO/00057", "create_failure", "Example failure message"]
    ]
  }
}
```

A successful call returns `{"jsonrpc": "2.0", "id": "1", "result": true}`.

## Verify

1. Create an order and save it without confirming. Nothing is published.
2. Cancel it. Nothing is published, because it never left draft.
3. Create a second order and confirm it. The server log shows
   `Published Add for Manufacturing Order … to Solace (HTTP 200)`, and the message arrives on the Add
   topic.
4. Change the quantity. An Update is published.
5. Cancel a confirmed order. A Cancel is published.
6. Point `solace_bridge.rest_create_url` at an unreachable host and confirm another order. The badge
   shows **Create Failure** and a note and notification appear.

## Compatibility

The payload uses `mrp.production.date_planned_start` and `date_planned_finished`. These names have
changed between major Odoo versions, so verify them on any version other than 16, the version this module was built and tested on. The form view
inherits `mrp.mrp_production_form_view` and anchors on the `state` field in the header; if the xpath
does not resolve on another version, Odoo raises a view-inheritance error at install.
