# 6. The inbound adapters (Odoo to B2MML)

There is one inbound adapter per transaction: `odoo-inbound-process.bpmn`, `odoo-inbound-change.bpmn`
and `odoo-inbound-cancel.bpmn`. They are the same shape. This chapter walks through Process; Change and
Cancel differ only in their webhook, schemas, transform and topic.

## The model

```
Receive Odoo Add ─► Validate Odoo payload ─► Transform to B2MML Process ─► Publish B2MML Process ─► End
 from Solace              │ Schema invalid                                       │ Solace unavailable
                          ▼                                                      ▼
              Notify Odoo: invalid payload                        Notify Odoo: Solace unavailable
                          ▼                                                      ▼
                       Rejected                                                Failed
```

### 1. Receive Odoo Add from Solace

An **inbound webhook** start event with context `odoo-operationsschedule-process`. The RDP posts the raw
Odoo event to `/inbound/odoo-operationsschedule-process`. The start event's result expression
stores the request body as a process variable:

```
={odooPayload: request.body}
```

The webhook acknowledges the HTTP request when the process instance is created, so the RDP removes the
message from the queue as soon as Camunda has accepted it.

### 2. Validate Odoo payload

The validator checks `odooPayload` against `camunda/schemas/raw-odoo-productionorder.schema.json`,
embedded in the task. The raw event looks like this:

```json
{
  "BODID": "6f0b1e0c-3f3a-4d0d-9f4e-0d9a5e8b7c11",
  "workOrders": [
    {
      "id": "WH/MO/00057",
      "odoo_id": 57,
      "display_name": "WH/MO/00057",
      "date_planned_start": "2026-01-01 08:00:00",
      "date_planned_finished": "2026-01-01 16:00:00",
      "product_qty": 10,
      "bom_id": [12, "Widget"],
      "state": "confirmed"
    }
  ]
}
```

`bom_id` is Odoo's many-to-one pair, `[id, display name]`; the display name is the material.

Validating the *raw* event guards the transform: a missing field would otherwise surface as a
silently empty B2MML field.

### 3. Transform to B2MML Process

A JSONata expression turns each work order into an `OperationsSchedule` item and stamps it with the
hierarchy scope:

```jsonata
"DataArea": {
  "Process": {},
  "OperationsSchedule": $append([], workOrders.{
    "ID": id,
    "HierarchyScope": {
      "EquipmentID": "ASW.Southpark.Production",
      "EquipmentLevel": "Area"
    },
    "OperationsRequest": [{
      "ID": id & "." & id,
      "StartTime": $replace(date_planned_start, " ", "T") & "Z",
      "EndTime": $replace(date_planned_finished, " ", "T") & "Z",
      "SegmentRequirement": [{ … "MaterialRequirement": [{
        "MaterialDefinitionID": [bom_id[1]],
        "Quantity": [{ "QuantityString": $string(product_qty), "UnitOfMeasure": "EA" }],
        "MaterialUse": "Produced"
      }] }]
    }]
  })
}
```

Worth noting:

- `$append([], …)` guarantees an array even when there is exactly one work order. JSONata would
  otherwise return a bare object.
- JSONata indexing is 0-based while FEEL (used in the surrounding expressions) is 1-based: `bom_id[1]` here is
  the second item of the pair, the name. In FEEL, `odooPayload.workOrders[1]` is the first work order.
- Times are converted from Odoo's `YYYY-MM-DD HH:MM:SS` (UTC) to ISO 8601. The sample time values in this
  tutorial are only illustrative.
- The IDs repeat the order name (`WH/MO/00057.WH/MO/00057`). B2MML IDs nest hierarchically: the
  request ID is the schedule ID plus the request's own ID, and here they are the same. This is
  by design.
- The result is exposed as `b2mmlResult`.

A second validation, of the B2MML result against `b2mml-processoperationsschedule.schema.json`,
happens in the Kanoa adapter, which is the first consumer. Messages are validated where they are
consumed.

### 4. Publish B2MML Process

An HTTP connector task POSTs `b2mmlResult` to
`http://solace.example.com:9000/Odoo/v1/ASW/Southpark/Production/OperationsSchedule/Process`.
Solace answers `200` when the message is accepted. A Solace queue subscribed to that topic stores it.

The task has `retries = 3` and `retryBackoff = PT3S`; failure handling is in chapter 9.

## Change and Cancel

| | Process | Change | Cancel |
|---|---|---|---|
| Webhook context | `odoo-operationsschedule-process` | `…-change` | `…-cancel` |
| Raw schema | `raw-odoo-productionorder` | `raw-odoo-productionorder` | `raw-odoo-productionorder-cancel` |
| Published topic | `…/Process` | `…/Change` | `…/Cancel` |
| Failure badge | `create_failure` | `change_failure` | `cancel_failure` |

A Cancel carries only the order identity. The Cancel transform emits `{ID, HierarchyScope}` and
nothing else.

## Next

[7. The Kanoa adapters and WebDev scripts](07-kanoa-adapters.md)
