# 8. The outbound adapters (B2MML to Odoo)

The outbound adapters are the shortest processes in the repository: `odoo-outbound-acknowledge.bpmn`,
`odoo-outbound-respond.bpmn` and `odoo-outbound-confirm.bpmn`.

```
Receive B2MML Acknowledge ─► Validate B2MML Acknowledge ─► Write sync result to Odoo ─► End
 from Solace                         │ Schema invalid
                                     ▼
                     Notify Odoo of invalid Acknowledge ─► Rejected
```

## Receive and validate

The webhook context is `b2mml-operationsschedule-acknowledge` (or `-respond`, `-confirm`). The start
event stores the body, for example `={acknowledge: request.body}`. The body is validated against
`b2mml-acknowledgeoperationsschedule.schema.json`.

## Write the result to Odoo

An HTTP task calls Odoo's JSON-RPC interface and runs `solace_sync_result_by_name` on `mrp.production`
([chapter 4](04-odoo.md)):

```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "odoo", 2, "admin",
      "mrp.production", "solace_sync_result_by_name",
      [ "<order name>", "<status>", "<error message or false>" ]
    ]
  }
}
```

The three arguments come from the message:

| Argument | Source |
|----------|--------|
| order name | `DataArea.OperationsSchedule[1].ID` |
| status | `create_success`, `change_success` or `cancel_success` when `@actionCode` is `Accepted`; the matching `_failure` otherwise |
| error message | `false` when accepted; the response's `Description` when rejected |

An accepted response sets the badge. A rejected one also posts the MES's reason on the order's
chatter and pops it up for the followers.

The mapping is the same in all three adapters: Acknowledge sets `create_*`, Respond sets `change_*`,
Confirm sets `cancel_*`.

## Odoo reports errors in a 200

Odoo's JSON-RPC answers HTTP 200 even when the call fails; the error is in the body. The task stores the
body (`={odooResult: response.body}`) so a failed write-back is visible in Operate on the process
instance.

## Invalid responses

If a response fails validation, the adapter tells Odoo that the sync failed ("Received an invalid
B2MML Respond: " followed by the schema errors), using the order `ID` from the message, so the user is
not left waiting for a badge that will never arrive. A response too damaged to carry an `ID` cannot be
matched to an order, and ends as an incident in Operate.

## Next

[9. Failure handling](09-failure-handling.md)
