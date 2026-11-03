# Glossary

| Term | Meaning |
|------|---------|
| **B2MML** | Business To Manufacturing Markup Language. The XML and JSON schemas that implement the ISA-95 Part 5 transactions. This tutorial uses its JSON form. |
| **BODID** | Business Object Document ID. A UUID that identifies one B2MML message. A response carries its own BODID and repeats the request's in `OriginalApplicationArea`. |
| **BPMN** | Business Process Model and Notation. The graphical language Camunda executes. |
| **Connector (Camunda)** | A reusable task type. The HTTP connector ships with Camunda; this repository adds a JSON Schema validator and a JSONata transform. |
| **DMQ** | Dead message queue. A Solace queue that keeps messages that were discarded from another queue. |
| **Element template** | A JSON file that tells Camunda Modeler how to show a connector's task: its name, inputs and outputs. |
| **EquipmentLevel** | The ISA-95 level of a `HierarchyScope`: Enterprise, Site, Area or Work Center. |
| **FEEL** | Friendly Enough Expression Language. Camunda's expression language, 1-based for list indexing. |
| **HierarchyScope** | The part of a B2MML message that says where in the ISA-95 equipment hierarchy the exchange belongs. Here: `ASW.Southpark.Production`, level Area. |
| **ISA-95** | The standard (IEC 62264) for integrating enterprise and control systems. |
| **JSONata** | A query and transformation language for JSON, 0-based for list indexing. |
| **MES** | Manufacturing execution system. Here: Kanoa, on Ignition. |
| **MO** | Manufacturing Order. Odoo's production order. |
| **OperationsSchedule** | The B2MML noun for a schedule of production requests. Its verbs here are Process, Change and Cancel, with Acknowledge, Respond and Confirm as responses. |
| **Operate** | Camunda's tool for watching process instances and handling incidents. |
| **RDP** | REST Delivery Point. A Solace object that takes messages from a queue and posts them to a web address. |
| **SEMP** | Solace Element Management Protocol. The management API the scripts in `solace/` use. |
| **Topic** | A hierarchical address a publisher sends to, such as `Odoo/v1/ASW/Southpark/Production/OperationsSchedule/Process`. |
| **WebDev** | Ignition's module for serving HTTP endpoints from Python scripts. Kanoa's side of the integration. |
| **Webhook (Camunda)** | An inbound connector that starts a process instance when it receives an HTTP request. |
