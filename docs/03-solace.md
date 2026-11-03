# 3. Solace: topics, queues and REST Delivery Points

Solace is the spine of the design. Publishers send to **topics**. **Queues** subscribe to topics and
store what matches. **REST Delivery Points (RDPs)** pull from a queue and POST each message to a web
address, which here is a Camunda inbound webhook.

```
publisher ──POST──► topic ──► queue ──► RDP ──POST──► Camunda webhook
```

## What to create

Twelve queue/RDP pairs: three for the raw Odoo events and nine for B2MML.

| Stage | Topic | Queue | RDP | Camunda webhook |
|-------|-------|-------|-----|-----------------|
| Raw Add | `Odoo/v1/Manufacturing/ProductionOrder/Add` | `q.odoo.v1.manufacturing.productionorder.add` | `rdp.camunda.odoo.process` | `odoo-operationsschedule-process` |
| Raw Update | `…/ProductionOrder/Update` | `q.odoo.v1.manufacturing.productionorder.update` | `rdp.camunda.odoo.update` | `odoo-operationsschedule-change` |
| Raw Cancel | `…/ProductionOrder/Cancel` | `q.odoo.v1.manufacturing.productionorder.cancel` | `rdp.camunda.odoo.cancel` | `odoo-operationsschedule-cancel` |
| Process | `Odoo/v1/ASW/Southpark/Production/OperationsSchedule/Process` | `q.odoo.v1.asw.southpark.production.operationsschedule.process` | `rdp.camunda.kanoa.process` | `b2mml-operationsschedule-process` |
| Change | `…/OperationsSchedule/Change` | `…operationsschedule.change` | `rdp.camunda.kanoa.change` | `b2mml-operationsschedule-change` |
| Cancel | `…/OperationsSchedule/Cancel` | `…operationsschedule.cancel` | `rdp.camunda.kanoa.cancel` | `b2mml-operationsschedule-cancel` |
| Acknowledge | `…/OperationsSchedule/Acknowledge` | `…operationsschedule.acknowledge` | `rdp.camunda.odoo.acknowledge` | `b2mml-operationsschedule-acknowledge` |
| Respond | `…/OperationsSchedule/Respond` | `…operationsschedule.respond` | `rdp.camunda.odoo.respond` | `b2mml-operationsschedule-respond` |
| Confirm | `…/OperationsSchedule/Confirm` | `…operationsschedule.confirm` | `rdp.camunda.odoo.confirm` | `b2mml-operationsschedule-confirm` |

The RDP names say which Camunda process the RDP feeds: `rdp.camunda.odoo.*` ends in an Odoo-facing
adapter and `rdp.camunda.kanoa.*` ends in a Kanoa-facing adapter.

The queue names mirror the topics, in lower case, with dots in place of slashes.

## Step 1: queues and subscriptions

`solace/create_queues.py` creates all nine queues, each with its topic subscription. Run it with
`--dry-run` first, then without:

```bash
SEMP_USER=admin SEMP_PASS=admin python3 solace/create_queues.py \
    --semp-url http://solace.example.com:8080 --vpn default --dry-run
```

It is safe to run again: queues that exist are left alone, and a missing subscription is added to an
existing queue. To create them by hand instead, use the broker manager: create each queue from the
table, then add a **subscription** with the topic from the table. A queue with no subscription
receives nothing.

Every queue has these settings:

| Setting | Value | Why |
|---------|-------|-----|
| Type | durable, access type exclusive | One consumer, the RDP, receives in order |
| Ingress and egress | enabled | |
| Maximum redelivery count | `0` (unlimited) | A message is retried until delivered, never dropped because Camunda was slow |
| Time to live | `0` (none) | Messages outlive an outage |
| Dead message queue | `#DEAD_MSG_QUEUE` | Anything that is ever discarded can be found |
| Maximum spool usage | per queue, in MB | Size for the longest outage you must survive |

The message VPN has its own total spool limit (Message Spool → maximum spool usage), which caps
the sum of all queues regardless of each queue's own quota. Check it as well as the queue quotas.

When finished, the queue list in the broker manager shows nine durable, exclusive queues, each with
one consumer (its RDP).

## Step 2: the first RDP, by hand

Create `rdp.camunda.odoo.process` in the broker manager. It is the template for the rest.

1. Create the RDP, bound to the raw Add queue.
2. Add a **REST consumer** pointing at your Camunda Connector Runtime: its remote host and the
   port its inbound connectors listen on, HTTP method `POST`, no TLS in a lab. A consumer named
   `camunda-connectors` works; the script copies whatever name the template uses.
3. Add a **queue binding** for the raw Add queue, with the **post request target**
   `/inbound/odoo-operationsschedule-process`.
4. Enable the RDP.

## Step 3: the remaining RDPs, by script

`solace/create_rdps.py` copies the REST consumer and queue-binding settings from a template RDP and
creates the six B2MML RDPs, one per queue, with the right post-request targets. Run it with
`--dry-run` first:

```bash
SEMP_USER=admin SEMP_PASS=admin python3 solace/create_rdps.py \
    --semp-url http://solace.example.com:8080 --vpn default --dry-run
```

then without it. It is safe to run again: objects that exist are left alone. `--no-enable` leaves the
new RDPs disabled. The raw `update` and `cancel` RDPs are created by hand, the same way as the first.

Queues must exist before the script runs; it creates RDPs, consumers and bindings only.

## Exporting the configuration

`solace/export_config.py` reads the queues (with their topic subscriptions) and the RDPs (with their
REST consumers and queue bindings) from a running broker through SEMP v2 and writes them to a JSON
file. It changes nothing. Use it to check a build against this chapter, to compare two environments
with `diff`, or to keep a record under version control:

```bash
SEMP_USER=admin SEMP_PASS=admin python3 solace/export_config.py \
    --semp-url http://solace.example.com:8080 --vpn default --out solace-config.json
```

By default it exports the queues named `q.odoo.*` and the RDPs named `rdp.camunda.*`; change that with
`--queue-filter` and `--rdp-filter`. Password attributes are never included.

## RDP settings used

Each RDP has one REST consumer and one queue binding:

| Setting | Value |
|---------|-------|
| REST consumer | HTTP method `POST`, no TLS, authentication scheme none |
| Retry delay | 3 seconds between delivery attempts |
| Maximum post wait time | 30 seconds for Camunda to answer |
| Outgoing connection count | 3 |
| Rejected status code list | empty |
| Queue binding | the queue's name, with post request target `/inbound/<webhook context>` |

The message VPN accepts REST publishes on the plain-text port `9000` with no basic authentication.
That is why the BPMN publish tasks and the Odoo module send no credentials in a lab. Turn
authentication on, and use the TLS port, before using this outside a lab.

## How delivery behaves

The RDP decides what happens next from the HTTP status Camunda returns. Per the Solace REST
documentation:

- `200`, `201`, `204` and `205` **acknowledge** the message. It leaves the queue.
- Every `4xx` and `5xx` is **retried**, by default without a limit.
- Delivery is **at least once**. A message can arrive twice if Camunda processed it but its reply
  was lost.

This is what makes a Camunda outage harmless: while the webhook is unreachable the RDP keeps
retrying and the queue keeps spooling, and the first reachable moment delivers everything in order.

The publishers in this repository send no `Solace-Delivery-Mode` header. The tests in
[chapter 10](10-testing.md), including taking Camunda offline, show messages spooling in the queue and
being delivered afterwards. If you want the mode to be explicit, add `Solace-Delivery-Mode: persistent`
to the publish request headers.

## Next

[4. Odoo: publishing events and recording results](04-odoo.md)
