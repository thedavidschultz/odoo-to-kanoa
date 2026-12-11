# Changelog

## Unreleased

- Data contracts: `docs/contracts/OperationsSchedule.plantuml`, a sequence diagram of Process, Change and
  Cancel (contracts 1xx, 2xx and 3xx) with every endpoint, payload, HTTP status and error message.

## 1.0.0

First public release.

- Odoo → Solace → Camunda 8 → Kanoa integration for three transactions: Process/Acknowledge,
  Change/Respond and Cancel/Confirm.
- B2MML `OperationsSchedule` messages addressed by the ISA-95 hierarchy scope
  `ASW/Southpark/Production`, with `HierarchyScope` in each message.
- JSON Schema validation of every message, with a JSON Schema validation connector and a JSONata
  transform connector.
- Failure handling: a rejected order, an unreachable MES, a Camunda outage and a Solace outage each end in
  a status badge, a chatter note and a pop-up in Odoo.
- Solace scripts that create the queues and REST Delivery Points and export a broker's configuration.
- An 11-chapter tutorial.
