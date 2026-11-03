# 5. Camunda: connectors, templates and project layout

Nine BPMN processes do all the orchestration. Each is a short, linear model built from three kinds
of building blocks:

| Task | Connector | Purpose |
|------|-----------|---------|
| Validate | `io.amarach:json-schema-validate:1` | Check a message against a JSON Schema |
| Transform | `io.amarach:jsonata-transform:1` | Reshape JSON with a JSONata expression |
| Call | `io.camunda:http-json:1` (built in) | HTTP POST to Solace, Odoo or Kanoa |

and one **inbound webhook** start event per process, which is how Solace RDPs start an instance.

## The two custom connectors

The HTTP connector ships with Camunda. The other two are small custom outbound connectors, one task
type each.

### JSON Schema validate

The source is in `camunda/connectors/json-schema-validate-connector/`. See its own README for the
inputs and outputs. In short, it takes a `payload` and a `schema` and validates one against the
other (networknt json-schema-validator). A valid payload completes the task with `valid: true`. An
invalid one fails the task with the error code `SCHEMA_INVALID` and a message listing the violations.
The task's `errorExpression` header turns that into a catchable BPMN error, and an error boundary
event routes it to a rejection path.

Build and install:

```bash
cd camunda/connectors/json-schema-validate-connector
mvn clean package
cp target/json-schema-validate-connector-1.0.0.jar <c8run>/custom_connectors/
```

Restart the Connector Runtime; it loads the jar at startup.

### JSONata transform

The source is in `camunda/connectors/jsonata-transform-connector/`. The task type
`io.amarach:jsonata-transform:1` evaluates a JSONata expression against a `payload` and returns the
result. It contains no business logic: the processes use it for every reshaping step, and the
expressions live inside the BPMN files, in the task's **expression** input, where they can be read and
changed in the Modeler. Build and install it the same way:

```bash
cd camunda/connectors/jsonata-transform-connector
mvn clean package
cp target/jsonata-transform-connector-1.0.0.jar <c8run>/custom_connectors/
```

## Element templates

A task type only appears in Camunda Modeler's *Change element* menu if the Modeler has an element
template for it. This repository keeps the templates for both connectors in
`.camunda/element-templates/`, where the Modeler looks for templates relative to the project.

> Modeler loads templates from two places: the project's `.camunda/element-templates/` folder and the
> global `resources/element-templates/` folder in its application data. A template left in either place
> is loaded. If you change a template, replace every copy, restart the Modeler completely, and clear
> the log panel, which keeps old warnings.

Open the repository folder as the Modeler project so the project template is found.

## Secrets and configuration

The processes in this repository use literal URLs and the lab credentials so that they can be read
as plain BPMN. For real use, move them into Camunda secrets and reference them as
`{{secrets.NAME}}` in the connector inputs. In c8run, secrets are supplied as environment variables
to the Connector Runtime.

## Deploying

Deploy the nine files with the Modeler's *Deploy* button, or with the CLI:

```bash
zbctl deploy camunda/bpmn/inbound/*.bpmn camunda/bpmn/kanoa/*.bpmn camunda/bpmn/outbound/*.bpmn
```

Process ids are stable across the repository, so a redeploy replaces the previous version and new
messages use it immediately:

Files are under `camunda/bpmn/`.

| File | Process id |
|------|------------|
| `inbound/odoo-inbound-process.bpmn` | `Process_odoo_process` |
| `inbound/odoo-inbound-change.bpmn` | `Process_odoo_change` |
| `inbound/odoo-inbound-cancel.bpmn` | `Process_odoo_cancel` |
| `kanoa/kanoa-mes-adapter-process.bpmn` | `Process_kanoa_process` |
| `kanoa/kanoa-mes-adapter-change.bpmn` | `Process_kanoa_change` |
| `kanoa/kanoa-mes-adapter-cancel.bpmn` | `Process_kanoa_cancel` |
| `outbound/odoo-outbound-acknowledge.bpmn` | `Process_odoo_acknowledge` |
| `outbound/odoo-outbound-respond.bpmn` | `Process_odoo_respond` |
| `outbound/odoo-outbound-confirm.bpmn` | `Process_odoo_confirm` |

Each process starts from an inbound webhook whose **context** matches the post-request target of
an RDP from [chapter 3](03-solace.md). The webhook is live as soon as the process is deployed;
confirm in Operate that the process shows no incidents.

> **Deploy order in the BPMN XML.** Zeebe validates the BPMN schema strictly: within a process, flow
> elements (tasks, events, flows) must come before artifacts (text annotations and associations).
> If you edit a file by hand and append elements at the end, the deploy fails with a
> `cvc-complex-type` error. The Modeler writes them in the right order.

## Next

[6. The inbound adapters (Odoo to B2MML)](06-inbound-adapters.md)
