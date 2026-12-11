# Data contracts

`OperationsSchedule.plantuml` documents every call in the integration as a sequence diagram. Each arrow
that crosses a system boundary has a numbered contract note with the URL, method, headers, a sample body,
the response, and the error messages that can occur.

| Section | Contracts | Transaction |
|---|---|---|
| Process | 101 to 111 | Odoo confirms a Manufacturing Order; Kanoa creates the work order; an Acknowledge returns |
| Change | 201 to 211 | Odoo changes the order; Kanoa updates the work order; a Respond returns |
| Cancel | 301 to 311 | Odoo cancels the order; Kanoa cancels the work order; a Confirm returns |

The last two digits are the same in every section:

| Suffix | Hop |
|---|---|
| x01 | Odoo to Solace, raw event |
| x02 | Solace to Camunda, Odoo inbound adapter |
| x03 | Camunda to Odoo, invalid payload |
| x04 | Camunda to Solace, B2MML request |
| x05 | Camunda to Odoo, Solace unavailable |
| x06 | Solace to Camunda, Kanoa adapter |
| x07 | Camunda to Kanoa WebDev |
| x08 | Camunda to Solace, B2MML response |
| x09 | Solace to Camunda, Odoo outbound adapter |
| x10 | Camunda to Odoo, invalid response |
| x11 | Camunda to Odoo, result write-back |

Hosts are generic (`*.example.com`) and timestamps are UTC. Values in the sample bodies are illustrative.
The contracts are derived from the BPMN models in [`camunda/bpmn`](../../camunda/bpmn), the Kanoa scripts in
[`kanoa`](../../kanoa) and the Odoo module in [`odoo`](../../odoo).

## Viewing the diagram

- VS Code: install the PlantUML extension and press Alt+D.
- Command line: `java -jar plantuml.jar -tsvg docs/contracts/OperationsSchedule.plantuml` (needs Graphviz).
- Online: paste the file into a PlantUML server of your choice.
