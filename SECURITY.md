# Security notes

This repository is teaching material for lab and non-production use. It is deliberately simple, and
several choices are unsafe outside a lab:

| In this repository | Before real use |
|--------------------|-----------------|
| Default credentials (`admin`/`admin`, `demo`/`demo`) | Use your own credentials, stored as secrets |
| Credentials as literals in BPMN files | Use Camunda secrets (`{{secrets.NAME}}`) |
| Solace REST publishing with no authentication, on a plain-text port | Enable authentication and use the TLS port |
| Plain HTTP between all systems | Use TLS everywhere |
| Odoo password in the JSON-RPC calls | Use a dedicated integration user and an API key |
| Odoo system parameters hold the Solace credentials | System parameters are readable by anyone with Settings access; use a secrets store |
| Solace queues with a 1 GB spool quota per queue | Size for your longest tolerable outage |

## Do not commit

- `solace-config.json` from `solace/export_config.py`. It lists your broker's host names and settings
  (and is in `.gitignore`).
- BPMN files after you have replaced the `example.com` hosts and credentials with real ones.

## Reporting a problem

If you find a security problem in this repository's code, open an issue that describes it without
including real credentials, host names or customer data.
