# 10. Running and testing

Work through these in order. Each test names what to do, what to watch and what you should see.
Watch **Operate** in Camunda (process instances and incidents), the **queues** in the Solace broker
manager, and the **Manufacturing Order** form in Odoo.

## Happy path

### 1. Release (Process / Acknowledge)

1. In Odoo, create a Manufacturing Order and confirm it. The first exit from draft is the release.
2. Within a few seconds, three process instances complete in Operate, in this order:
   `Odoo Inbound Adapter - Process`, `Kanoa MES Adapter - Process`, `Odoo Outbound Adapter - Acknowledge`.
3. Kanoa has a production order named like the MO (for example `WH/MO/00057`), status `Released`,
   with no asset.
4. The MO form shows **Create Success**.

### 2. Change (Change / Respond)

Change the quantity or planned dates of the order. Expect the same three-step flow for Change, the
quantity and due date updated in Kanoa, and **Change Success**.

### 3. Cancel (Cancel / Confirm)

Cancel the order. Expect the Cancel flow, status `Cancelled` in Kanoa and **Cancel Success**.

## Failure tests

Run these once, to see the behavior described in [chapter 9](09-failure-handling.md). Release a new
order for each.

| Test | How | Expected |
|------|-----|----------|
| MES rejects: unknown material | Use a product whose name is not an item in Kanoa | **Create Failure**; chatter: "Material … does not exist in Kanoa" |
| MES rejects: duplicate | Publish the same Process event twice with the `curl` command below | **Create Failure**: "already exists in Kanoa" |
| MES rejects: unknown order | Change or cancel an order that Kanoa never received | **Change/Cancel Failure**: "does not exist in Kanoa" |
| WebDev endpoint disabled | Disable the `ProcessOperationsSchedule` resource | About 10 s, then **Create Failure**: "Kanoa did not respond: Not Implemented" |
| Gateway stopped | Stop the Ignition gateway | About 12 s, then **Create Failure** with the connection-aborted text |
| Network down | Disconnect the MES host | About a minute, then **Create Failure** |
| Camunda down | Stop Camunda, release an order, wait, start Camunda | The message waits in the queue; the flow completes right after Camunda starts, with **Create Success** |
| Solace down (from Odoo) | Block Odoo's access to Solace, release an order | About 5 s, then **Create Failure**, a note and a pop-up |

After each, restore the condition and confirm the next order succeeds.

## Inspecting a message

To see what is on the wire, publish from a shell instead of Odoo:

```bash
curl -s -X POST http://solace.example.com:9000/Odoo/v1/Manufacturing/ProductionOrder/Add \
  -H 'Content-Type: application/json' \
  -d '{"BODID":"6f0b1e0c-3f3a-4d0d-9f4e-0d9a5e8b7c11","workOrders":[{"id":"WH/MO/00099","odoo_id":99,
       "display_name":"WH/MO/00099","date_planned_start":"2026-01-01 08:00:00",
       "date_planned_finished":"2026-01-01 16:00:00","product_qty":10,"bom_id":[12,"Widget"],
       "state":"confirmed"}]}'
```

Open the process instances in Operate and select a task to see its input and output variables.
Remember that the Odoo order named in the payload must exist for the result to be written back.

To see a rejection, remove a required field from the payload (for example `product_qty`) and
publish it. The inbound adapter rejects it and Odoo is notified with the schema errors.

## Troubleshooting

| Symptom | Likely cause |
|---------|--------------|
| Nothing appears in Operate | The queue has no topic subscription, the RDP is disabled, or the RDP points at the wrong host or port. Check the queue's message count. |
| Queue grows and the RDP shows retries | Camunda is down or the webhook context does not match the post-request target. |
| Process starts, task fails with 404 | A wrong URL in an HTTP task. |
| Deploy fails with `cvc-complex-type` | Elements are out of order in the BPMN XML ([chapter 5](05-camunda-setup.md)). |
| Modeler shows "Malformed documentation URL" | An element template with an empty `documentationRef`; remove the field and restart the Modeler. |
| Result in Odoo never changes, no error | Odoo answers HTTP 200 with the error in the body; read `odooResult` in Operate. |
| Duplicate work: "already exists" after a retry | At-least-once delivery; the first attempt succeeded. |

## Next

[11. Properties, limits and extensions](11-limits-and-extensions.md)
