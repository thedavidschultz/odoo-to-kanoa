# 9. Failure handling

A design is judged by what it does when something is down. This chapter lists each failure, where it
is detected, what the flow does, and what the Odoo user sees.

## Principles

1. **Every failure ends in a defined result.** Either the order is synchronized, or Odoo shows a
   failure and a reason. Silence is reserved for things that cannot be detected.
2. **Retry what might heal, reject what will not.** A rejection by the MES is an answer and is not
   retried. A timeout is not an answer and is retried.
3. **Report to the user who can act.** Failures go to the Manufacturing Order's chatter and to its
   followers, not to a log.

## Failure matrix

| # | Failure | Detected by | What happens | What the Odoo user sees |
|---|---------|-------------|--------------|-------------------------|
| 1 | Camunda is down | Solace RDP | Messages wait in the queue; the RDP retries; everything is delivered when Camunda returns | Nothing, then the normal result a little late |
| 2 | Solace is unreachable from Odoo | Odoo module | The publish times out (5 s); the write is saved anyway | `… Failure` badge, a note and a pop-up |
| 3 | Solace is unreachable from Camunda (publishing a B2MML message) | Inbound adapter | Three attempts, 3 s apart, then the order is reported failed | `… Failure` badge with "Could not publish the B2MML … message to Solace" |
| 4 | Raw Odoo payload is invalid | Inbound adapter | Rejected before transformation | `… Failure` badge with the schema errors |
| 5 | B2MML request is invalid | Kanoa adapter | A rejection response is built from the request's identifiers and published | `… Failure` badge with the schema errors |
| 6 | MES rejects the order (400, 404, 409, 500) | Kanoa adapter | Not retried; the MES's own message is carried into the response | `… Failure` badge with the MES's description |
| 7 | MES does not respond (endpoint disabled, gateway stopped, network down) | Kanoa adapter | Retried three times, 5 s apart; after the last attempt the order is rejected | `… Failure` badge with "Kanoa did not respond: …" |
| 8 | B2MML response is invalid | Outbound adapter | Reported to Odoo from the identifiers in the message | `… Failure` badge with the schema errors |
| 9 | Odoo is down when the result is written back | Outbound adapter | The task fails; an incident is raised in Operate | Nothing; the order cannot be edited while Odoo is down either |

## How Camunda does it

### Retry

Camunda connector tasks have `retries`. The HTTP tasks that call the MES and publish to Solace use
`retries = 3` with a `retryBackoff` header (`PT5S` for the MES, `PT3S` for Solace). When a task
fails, Camunda calls its `errorExpression` header. Returning `null` means *retry*. Returning
`bpmnError(code, message, variables)` throws a BPMN error instead, which an error boundary event
can catch.

### The MES call

The Kanoa adapters' `errorExpression` separates a rejection from an outage:

```feel
if (error.code = "400" or error.code = "404" or error.code = "409" or error.code = "500")
   and error.response.body.success != null
then bpmnError("MES_REJECTED", error.message, {mesResponse: error.response.body})
else if job.retries <= 1
then bpmnError("MES_REJECTED", error.message,
     {mesResponse: {success: false, description: "Kanoa did not respond: " + error.message}})
else null
```

- If the MES answered with one of its business status codes **and** a JSON body with a `success`
  field, it is a rejection: stop retrying, throw `MES_REJECTED`, carry the MES's body forward.
- Otherwise it is an outage. While retries remain (`job.retries > 1`), return `null` to retry. On the last
  attempt, throw the same `MES_REJECTED` with a synthetic body.

Because both paths throw the same error with the same variable, the rest of the process is
identical: the transform builds a `Rejected` response and the outbound adapter reports it.

What an outage looks like depends on how it fails, and takes different times to be detected:

| Condition | Time to fail | Message |
|-----------|--------------|---------|
| WebDev endpoint disabled | about 10 s | `Kanoa did not respond: Not Implemented` (the gateway answers 501) |
| Ignition gateway stopped | about 12 s | `Kanoa did not respond: … An error occurred while executing the request, or the connection was aborted` |
| Network down | about 1 minute | the same text as above, after connection timeouts |

### Why "Odoo down" is not handled

If Odoo is down, nobody can create, change or cancel a Manufacturing Order, so no new events are
produced. An in-flight write-back that fails is a Camunda incident, visible in Operate, and can be
retried from there once Odoo is back.

### The rejection response

A rejection is a normal B2MML response with `@actionCode` `Rejected` and a `Description`. Schema
failure uses a stripped-down builder, "Build minimal rejection", that needs only the BODID and work order
IDs of the original message, because the original may be too malformed for the regular transform.

## Delivery guarantees

- Between systems, delivery is **at least once**: a Solace RDP may deliver a message more than
  once if it did not see the acknowledgement.
- The Kanoa **Process** endpoint is protected against duplicates: a second create for the same order
  name returns `409`, which is reported as a rejection.
- Change and Cancel are naturally safe to repeat.

## Next

[10. Running and testing](10-testing.md)
