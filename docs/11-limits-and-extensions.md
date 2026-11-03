# 11. Properties, limits and extensions

## Properties to know

- **At-least-once delivery.** Solace delivers a message until it is acknowledged. A duplicate is
  possible, and the design tolerates it: Process is protected by the MES's `409`, and Change and
  Cancel are idempotent.
- **No resend action.** A rejected order is not resent from Odoo. The remedy is to cancel it and
  create a new one. Cancelling an order the MES never received returns a `404` and a failure note
  on the order. That is expected, and harmless.
- **Duplicate B2MML IDs.** The order name appears at the schedule level and again, joined to itself
  (`WH/MO/00057.WH/MO/00057`), at the request level. This is how B2MML nests identifiers, and
  here both levels are the same order.
- **The write-back path trusts Odoo.** If Odoo is down when a response arrives, the outbound adapter
  cannot report it; it raises an incident. If the publish of a response fails after the MES
  succeeded, there is no handler and the order stays unsynchronized in Odoo even though the MES has it.
- **Ordering.** An RDP with more than one outgoing connection can deliver messages concurrently, so two
  messages for the same order, such as a quick Change after a Process, are not guaranteed to be handled
  in the order they were published. Set the REST consumer's outgoing connection count to 1 where
  order matters more than throughput.
- **Time.** The times in the examples are UTC with the ISO 8601 `T` and `Z`. Odoo supplies UTC; the
  transform only reformats it.
- **Master data.** Materials and units are not created by the flow. They must exist in Kanoa.

## Recommended Solace settings

| Setting | Value | Why |
|---------|-------|-----|
| Queue maximum redelivery | none | A message must not be discarded because Camunda was slow |
| Queue time to live | none | Messages outlive an outage |
| Dead message queue | enabled | Anything discarded is findable |
| Spool quota | sized for the longest tolerable outage | A full queue rejects publishers |
| Brokers | two, with monitoring | Solace is the one part the design assumes always available |

## Extensions

### Work Center scope

ISA-95 allows a second addressing pattern, `Enterprise/Site/Area/Work Center`, in which the sender has
already chosen the work center, so the planner there decides only the start and end times. To add it:

1. Source the work center in Odoo. A Manufacturing Order has none; its work orders (operations) do.
   Either publish the work center with each operation or add a work-center field on the order.
2. Extend the topic: `Odoo/v1/ASW/Southpark/Production/<WorkCenter>/OperationsSchedule/<Verb>`.
3. Set `HierarchyScope` to `EquipmentID: "ASW.Southpark.Production.<WorkCenter>"` and
   `EquipmentLevel: "WorkCenter"` in the inbound transforms.
4. In the Process script, resolve the work center to a Kanoa asset and set `assetId`.
5. Subscribe the queues with a wildcard (`*`) in the work center position.

The Area-level flow in this repository is unchanged by that: it is the same adapters and a richer
address.

### Reversible transaction

Today a failed leg leaves the other system as it was. Where the two systems must always agree, the
flow can become a saga: on a rejection, Odoo's change is rolled back by a compensating event. Camunda's
BPMN compensation fits this, and it is a natural next chapter.

### More consumers

Because Odoo publishes a fact and not a command, anything else can subscribe to the same topic: a
data historian, a notification service, a digital twin. Add a queue with the topic subscription and
a new consumer. Nothing upstream changes.

### More MES transactions

The same three adapters and verb pairs extend to other B2MML nouns (`ProductionPerformance`,
`MaterialInformation`). Add the schemas, the topics and one adapter per direction.
