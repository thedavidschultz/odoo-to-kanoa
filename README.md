# odoo-to-kanoa

**A working, tutorial-grade example of an event-driven architecture for manufacturing:** a Manufacturing
Order released in Odoo becomes a Production Order in Kanoa MES, carried by Solace PubSub+ and orchestrated
in Camunda 8, using ISA-95 / B2MML `OperationsSchedule` messages.

> **Status:** a proof of concept and teaching material for lab and non-production use. It uses default
> credentials and plain HTTP so that every step is easy to follow. See [SECURITY.md](SECURITY.md) before
> adapting any of it.

## What it does

A user releases, changes or cancels a Manufacturing Order in Odoo. Neither Odoo nor Kanoa knows the other
exists:

- **Odoo** publishes what happened, as a plain business event.
- **Solace PubSub+** carries every message and guarantees delivery.
- **Camunda 8** orchestrates: it validates, transforms and routes each message in BPMN.
- **Kanoa** (Ignition WebDev endpoints) executes the order in the MES and answers.
- The messages between the layers are **B2MML** (ISA-95 Part 5) `OperationsSchedule` transactions,
  addressed by the ISA-95 equipment hierarchy: `ASW/Southpark/Production`.

```
Odoo ──► Solace ──► Camunda ──► Solace ──► Camunda ──► Kanoa
 MO      raw event   inbound     B2MML      Kanoa        WebDev
released             adapter     Process    adapter      endpoint
   ▲                                                       │
   │      Camunda        Solace       Camunda               │
   └───── outbound ◄──── B2MML ◄───── Kanoa adapter ◄───────┘
          adapter        Acknowledge  (response)
```

The same pattern repeats for three transactions:

| Odoo event | Request (B2MML) | Response (B2MML) | Kanoa action                 |
|------------|-----------------|------------------|------------------------------|
| Release    | `Process`       | `Acknowledge`    | create the production order  |
| Modify     | `Change`        | `Respond`        | update quantity and due date |
| Cancel     | `Cancel`        | `Confirm`        | set status to Cancelled      |

The result of each transaction is written back to the Manufacturing Order in Odoo as a status badge
(Create/Change/Cancel Success or Failure). Failures also post a chatter note and a pop-up to the order's
followers.

## What you will learn

1. Why and how to decouple an ERP from an MES with an event broker.
2. How to model an integration as ISA-95 / B2MML verb-noun transactions (Process/Acknowledge,
   Change/Respond, Cancel/Confirm).
3. How to address messages with the ISA-95 hierarchy scope (Enterprise/Site/Area).
4. How to build small, single-purpose BPMN adapters in Camunda 8 with JSON Schema validation and JSONata
   transformation.
5. How to design for failure: an unreachable MES, a rejected order, a Camunda outage and a Solace outage
   each end in a defined, visible result.

## Components and versions

| Component | Version used |
|-----------|--------------|
| Odoo | 16 Community, Manufacturing app |
| Solace PubSub+ | Standard edition, default message VPN |
| Camunda 8 | 8.8 (c8run), Connector Runtime 8.8 |
| Camunda Modeler | 5.x |
| Ignition and Kanoa MES | Ignition 8.x with the WebDev module |
| Java and Maven | 17 and 3.9, to build the two custom connectors |
| Python | 3.9+, for the scripts in `solace/` |

## Quick start

The full walk-through is in [docs/](docs/01-architecture.md); in outline:

1. **Solace:** create the queues and REST Delivery Points.

   ```bash
   SEMP_USER=admin SEMP_PASS=admin python3 solace/create_queues.py --semp-url http://<solace-host>:8080
   # create the first RDP by hand (chapter 3), then:
   SEMP_USER=admin SEMP_PASS=admin python3 solace/create_rdps.py --semp-url http://<solace-host>:8080
   ```

2. **Odoo:** copy `odoo/odoo_solace_bridge/` into the addons path, install **Solace Bridge**, and set the
   `solace_bridge.rest_*_url` system parameters.
3. **Camunda:** build and install the two connectors, copy `.camunda/element-templates/` into your
   Modeler project, replace the `*.example.com` hosts in the BPMNs, and deploy `camunda/bpmn/`.
4. **Kanoa:** create the three WebDev resources from `kanoa/`.
5. **Try it:** release a Manufacturing Order in Odoo and watch the three process instances complete in
   Camunda Operate and the **Create Success** badge appear in Odoo ([chapter 10](docs/10-testing.md)).

## Repository layout

| Path | Contents |
|------|----------|
| `docs/` | The tutorial chapters. Start with [01-architecture](docs/01-architecture.md). |
| `docs/contracts/` | The data contracts as a PlantUML sequence diagram: every endpoint, payload and error message. |
| `odoo/` | `odoo_solace_bridge`, the Odoo 16 Community addon that publishes events and records results. |
| `solace/` | `create_queues.py` and `create_rdps.py` create the queues and the REST Delivery Points that feed Camunda; `export_config.py` exports them from a working broker. |
| `camunda/bpmn/` | Nine BPMN processes: `inbound/`, `kanoa/` and `outbound/` adapters. |
| `camunda/schemas/` | JSON Schemas for the raw Odoo events and the six B2MML messages. |
| `camunda/connectors/` | The two custom connectors (Java, Maven): JSON Schema validation and JSONata transform. |
| `.camunda/element-templates/` | Element templates that make the connectors available in Camunda Modeler. |
| `kanoa/` | The three Ignition WebDev scripts that implement the MES side. |

## Tutorial chapters

1. [Architecture](docs/01-architecture.md)
2. [Prerequisites and lab setup](docs/02-setup.md)
3. [Solace: topics, queues and REST Delivery Points](docs/03-solace.md)
4. [Odoo: publishing events and recording results](docs/04-odoo.md)
5. [Camunda: connectors, templates and project layout](docs/05-camunda-setup.md)
6. [The inbound adapters (Odoo to B2MML)](docs/06-inbound-adapters.md)
7. [The Kanoa adapters and WebDev scripts](docs/07-kanoa-adapters.md)
8. [The outbound adapters (B2MML to Odoo)](docs/08-outbound-adapters.md)
9. [Failure handling](docs/09-failure-handling.md)
10. [Running and testing](docs/10-testing.md)
11. [Properties, limits and extensions](docs/11-limits-and-extensions.md)

Also: [data contracts](docs/contracts/README.md), [glossary](docs/glossary.md), [changelog](CHANGELOG.md), [contributing](CONTRIBUTING.md) and
[security notes](SECURITY.md).

## Credentials used in this tutorial

Everything uses default or placeholder values so the examples run as written in a lab:

| System | Value |
|--------|-------|
| Solace PubSub+ | `admin` / `admin` |
| Camunda 8 (c8run) | `demo` / `demo` |
| Odoo | database `odoo`, user id `2`, login `admin` / password `admin` |
| Hosts | `odoo.example.com`, `solace.example.com`, `kanoa.example.com` |

Replace them with your own hosts and credentials, and never use default passwords outside a lab.

## License

No license file is included. Odoo's `__manifest__.py` declares `LGPL-3` for the `odoo_solace_bridge` addon,
as Odoo requires. Without a license for the rest of the repository, all rights are reserved by default; add
one if you want others to reuse it.

## About

Built by [Amárach StackWorks](https://amarach.io), a manufacturing systems integration consultancy
specializing in standards-based manufacturing operations management.
