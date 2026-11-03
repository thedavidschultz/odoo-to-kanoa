# 7. The Kanoa adapters and WebDev scripts

The Kanoa adapters are the only part of the flow that knows the MES. Each consumes a B2MML request,
calls an Ignition WebDev endpoint, and answers with the matching B2MML response.

## The model

```
Receive B2MML Process ─► Validate B2MML Process ─► Create Kanoa Work Order ─► Transform to B2MML ─► Publish B2MML
 from Solace                    │ Schema invalid           │ MES rejected          Acknowledge           Acknowledge
                                ▼                          │                          ▲
                   Build minimal rejection Acknowledge ────┴──────────────────────────┘
```

Both failure paths converge on a response. The adapter's contract is: *every request gets exactly one
response*, accepted or rejected.

### Validate

The first task validates the request against its B2MML schema. A message that fails never reaches the
MES.

### Call the MES

An HTTP connector POSTs the request body to the WebDev endpoint:

| Process | `…/system/webdev/_client_custom_mes/Odoo/ProcessOperationsSchedule` |
|---|---|
| Change | `…/ChangeOperationsSchedule` |
| Cancel | `…/CancelOperationsSchedule` |

The response body is stored as `mesResponse`. Retries and rejection handling are in chapter 9.

### Transform to the response

The transform receives the original request and the MES response:

```
payload = {original: b2mmlResult, mesResponse: mesResponse}
```

and builds an `AcknowledgeOperationsSchedule` (or Respond/Confirm). The pieces worth knowing:

- `ApplicationArea.BODID` is the BODID the MES returned, falling back to the request's BODID when
  there is none. A BODID identifies a single business document; the response is a new document and
  carries its own.
- `OriginalApplicationArea` repeats the request's BODID and creation time. This is how the
  receiver correlates a response with its request.
- `ResponseExpression.@actionCode` is `Accepted` when `mesResponse.success` is true, otherwise
  `Rejected`.
- `Description` carries the MES's own text: "Work order WH/MO/00057 created successfully", or why
  it was refused.
- `OperationsSchedule` echoes each `ID` and `HierarchyScope` so the response is addressed like the
  request.

### Publish

A last HTTP task POSTs the response to `…/OperationsSchedule/Acknowledge` (or Respond, Confirm).

## The WebDev scripts

The scripts in `kanoa/` are Ignition WebDev Python (Jython) endpoints. Create three **WebDev
resources** in a project named `_client_custom_mes`, in the folder `Odoo`, with the names
`ProcessOperationsSchedule`, `ChangeOperationsSchedule` and `CancelOperationsSchedule`. Use the method
`POST` and paste the script as the resource's handler.

All three have the same skeleton:

1. Generate a `BODID` before anything else, so even a malformed request gets a response.
2. Parse the payload. A structure problem returns `400`.
3. Check the state of the target:
   - Process requires the work order **not** to exist (`409` if it does).
   - Change and Cancel require it **to** exist (`404` if it does not).
4. Process and Change confirm that the material and the unit exist (`400` if either is missing).
5. Validate the due date and quantity (`400`).
6. Do the work, using the Kanoa scripting API (`system.kanoa.*`). An unexpected error returns `500`.
7. Return `{statusCode, success, description, BODID, workOrderName}`.

| Script | Kanoa operation |
|--------|-----------------|
| Process | `system.kanoa.order.addProductionOrder`, status `Released`, no asset |
| Change | `system.kanoa.order.updateProductionOrder` with the full current record plus the new quantity and due date |
| Cancel | `system.kanoa.order.updateProductionOrderField` setting `workOrderStatusId` to `Cancelled` |

Change updates the **whole** record: `updateProductionOrder` takes a complete `woInfo`, not a patch, so
the script starts from the current order and overwrites only what changes. That keeps the status,
mode and source intact.

### Status codes

The HTTP code is part of the contract with the adapter:

| Code | Meaning | Adapter treats as |
|------|---------|-------------------|
| 200 | Done | Accepted |
| 400 | Invalid input, or missing material or unit | Rejected, no retry |
| 404 | Change or Cancel of an order the MES does not have | Rejected, no retry |
| 409 | Process of an order the MES already has | Rejected, no retry |
| 500 | The script failed | Rejected, no retry |
| anything else | The MES did not answer properly | Retried, then rejected |

A response in the first group has a JSON body, which tells the adapter that *the MES* answered.
That is what separates a business rejection from an outage.

### Assets

The order is created with `assetId: None`. In ISA-95 terms the schedule is addressed to the Area; the
planner assigns a work center inside Kanoa.

## Next

[8. The outbound adapters (B2MML to Odoo)](08-outbound-adapters.md)
