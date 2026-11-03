# 1. Architecture

## The problem with point-to-point

The usual ERP-to-MES integration is a script in one system that calls an API in the other. It works
until the MES is down, the payload changes, a third system needs the same information, or someone
asks what happened to order 57. Each of those questions has to be answered in code that knows both
systems.

An event-driven architecture answers them structurally:

- A producer publishes a **fact** ("this order was released") and does not know who consumes it.
- A **broker** stores the message until a consumer takes it.
- **Orchestration** is a visible model, not buried code.
- Each system speaks to the layer next to it, in the vocabulary of its own domain.

## The four layers

| Layer | Product | Responsibility |
|-------|---------|----------------|
| ERP | Odoo 16 Community | Owns the Manufacturing Order. Publishes raw events, shows results. |
| Broker | Solace PubSub+ | Moves and stores every message. Guarantees delivery. |
| Orchestration | Camunda 8.8 | Validates, transforms, routes, retries and reports failure. |
| MES | Kanoa on Ignition | Owns the Production Order. Executes and answers. |

## Two vocabularies

Odoo publishes in its own terms: `Add`, `Update` and `Cancel` of a production order, with Odoo's
field names. These are the **raw** channels.

Everything beyond the first Camunda adapter speaks **B2MML**, the XML/JSON schema family of ISA-95
Part 5. B2MML transactions are a verb and a noun, where the verb states the intent and the response
verb states the outcome:

| Intent | Verb | Response verb |
|--------|------|---------------|
| Create | Process | Acknowledge |
| Modify | Change | Respond |
| Cancel | Cancel | Confirm |

The noun is `OperationsSchedule`. Translating from Odoo's vocabulary to B2MML happens once, in the
inbound adapter, so the MES side never sees an Odoo field and Odoo never sees a B2MML field
(other than the result it displays).

## Channels

Solace topics are hierarchical. The B2MML topics follow the ISA-95 equipment hierarchy, so the
channel states where in the enterprise the exchange belongs:

```
Odoo/v1/ASW/Southpark/Production/OperationsSchedule/Process
└─┬─┘ └┬┘ └─────────┬────────────┘ └───────┬───────┘ └──┬──┘
source ver  Enterprise/Site/Area      noun             verb
```

- `Odoo` is the source system.
- `v1` is the contract version, so a breaking change can run beside the old one.
- `ASW/Southpark/Production` is the hierarchy scope: Enterprise, Site, Area.
- `OperationsSchedule/<Verb>` is the noun and the B2MML verb.

The raw events use `Odoo/v1/Manufacturing/ProductionOrder/{Add,Update,Cancel}`.

### Hierarchy scope

ISA-95 defines two common places to address a schedule. They differ in who decides which work center
runs the order:

1. `Enterprise/Site/Area`: the schedule is addressed to a whole area. The scheduler or planner for
   that area decides **which work center** runs the order, and **when** (a start and an end time).
2. `Enterprise/Site/Area/Work Center`: the schedule is addressed to one work center, so the sender
   has already chosen where the order runs. The scheduler or planner for that work center decides only
   **when**: the start and end times.

This tutorial uses the first, with a fixed area, `Production`. The same scope appears in the topic and
in the message body, in `HierarchyScope`:

```json
"HierarchyScope": {
  "EquipmentID": "ASW.Southpark.Production",
  "EquipmentLevel": "Area"
}
```

The Kanoa production order is created without an asset (`assetId` is `None`); assigning the order
to a work center is the planner's job in Kanoa. Chapter 11 describes how the second pattern would be
added.

## Message flow for a release

1. A user releases a Manufacturing Order in Odoo. The Odoo module publishes
   `Odoo/v1/Manufacturing/ProductionOrder/Add` to Solace over REST.
2. A queue holds the message. A Solace REST Delivery Point (RDP) posts it to a Camunda inbound
   webhook.
3. The **inbound adapter** validates the raw event against its schema, transforms it into a B2MML
   `ProcessOperationsSchedule` and validates that, then publishes it to
   `…/OperationsSchedule/Process`.
4. A second queue and RDP deliver the B2MML message to the **Kanoa adapter**, which calls the
   Ignition WebDev endpoint.
5. Kanoa creates the production order and answers. The adapter transforms the answer into an
   `AcknowledgeOperationsSchedule` and publishes it to `…/OperationsSchedule/Acknowledge`.
6. A third queue and RDP deliver the Acknowledge to the **outbound adapter**, which writes the
   result into the Manufacturing Order in Odoo.

Change and Cancel are identical in shape, with their own topics, queues, adapters and schemas.

## Why three adapters per transaction

Each adapter has one job and one failure surface:

| Adapter | Job | Fails when |
|---------|-----|------------|
| Inbound | Odoo vocabulary → B2MML request | the event is malformed, or Solace is unreachable |
| Kanoa | B2MML request → MES call → B2MML response | the MES rejects the order or does not answer |
| Outbound | B2MML response → Odoo result | the response is malformed (Odoo being down is an incident) |

Replacing the MES means replacing one adapter. Adding a second consumer of the same request means
adding a queue, not touching the producer.

## Why every hop goes through Solace

It would be simpler for the inbound adapter to call the Kanoa adapter directly. Going through the
broker costs one queue and one RDP per hop and buys:

- **Durability.** If Camunda is down, the message waits in its queue and is delivered when Camunda
  returns. Nothing is lost and nobody retries by hand.
- **Observability.** Any hop can be tapped by another subscriber, for audit, analytics or a digital
  twin, without changing the flow.
- **Independence.** Any adapter can be redeployed, replaced or scaled without the others noticing.

Solace is treated as the highly available piece of the design: two brokers with monitoring. That is
the reason the flow does not attempt to survive a lost Solace message. It does handle the producer
being unable to reach Solace at all (chapter 9).

## Next

[2. Prerequisites and lab setup](02-setup.md)
