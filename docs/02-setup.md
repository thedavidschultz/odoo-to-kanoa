# 2. Prerequisites and lab setup

## What you need

| Component | Version used | Notes |
|-----------|--------------|-------|
| Solace PubSub+ | Standard edition, default message VPN | REST messaging enabled on port 9000, SEMP on 8080 |
| Camunda 8 | 8.8 (c8run) with Connector Runtime 8.8 | Self-managed, single node is enough |
| Camunda Modeler | 5.x | Desktop app |
| Odoo | 16 Community with the Manufacturing app | Plus the custom `odoo_solace_bridge` module |
| Ignition | 8.x with the Kanoa MES module | WebDev module installed |
| Java and Maven | 17 and 3.9 | To build the two custom connectors |
| Python | 3.9+ | For the scripts in `solace/` |

All of them can run on one machine or on separate VMs. The examples use these names:

| Service | Name in this repository |
|---------|-------------------------|
| Odoo JSON-RPC | `http://odoo.example.com:8069/jsonrpc` |
| Solace REST messaging | `http://solace.example.com:9000` |
| Solace SEMP | `http://solace.example.com:8080` |
| Kanoa WebDev | `http://kanoa.example.com:8088/system/webdev/_client_custom_mes/Odoo/` |

The BPMN files contain these names. Before deploying to your own environment, replace them. A
one-line `perl` substitution over `camunda/bpmn/**/*.bpmn` is the quickest way:

```bash
perl -0pi -e 's/odoo\.example\.com/my-odoo-host/g; s/solace\.example\.com/my-solace-host/g; s/kanoa\.example\.com/my-kanoa-host/g' camunda/bpmn/*/*.bpmn
```

The Odoo database name, user id and password appear in the inbound/outbound BPMNs as the
`execute_kw` arguments `"odoo", 2, "admin"`. Replace them the same way. For anything but a lab,
store credentials as Camunda secrets rather than literals (`{{secrets.NAME}}`).

## Default credentials

| System | User | Password |
|--------|------|----------|
| Solace PubSub+ | `admin` | `admin` |
| Camunda 8 (c8run) | `demo` | `demo` |
| Odoo (this tutorial) | `admin` | `admin` |

## Order of work

1. Install and start Solace, Camunda, Odoo and Ignition.
2. [Solace](03-solace.md): create queues and topic subscriptions, then RDPs.
3. [Odoo](04-odoo.md): install the module and set the REST parameters.
4. [Camunda](05-camunda-setup.md): build the connector, install the element template, deploy the
   BPMNs.
5. [Kanoa](07-kanoa-adapters.md): create the three WebDev endpoints from `kanoa/`.
6. [Test](10-testing.md).

## Master data the flow assumes

The integration moves orders, not master data. Before the first order, Kanoa must already contain:

- every material (item) that Odoo products map to, by the same name,
- a unit of measure named `units`,
- a mode named `Production`,
- an order source with id `1`, representing the ERP,
- a work order status named `Released` and one named `Cancelled`,
- a user named `SYSTEM`.

A missing material or unit is a deliberate rejection (HTTP 400): the data-integrity problem is
reported to the Odoo user, rather than silently repaired.

## Next

[3. Solace: topics, queues and REST Delivery Points](03-solace.md)
