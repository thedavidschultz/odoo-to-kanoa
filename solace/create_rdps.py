#!/usr/bin/env python3
"""Creates the REST Delivery Points (RDPs) that deliver B2MML messages from
Solace queues to Camunda inbound webhooks.

Each new RDP copies its REST consumer and queue binding settings from a
template RDP that already delivers to Camunda (default:
rdp.camunda.odoo.process), so only the RDP name, the queue and the webhook
path differ. Objects that already exist are left unchanged, so the script
can be run again safely. Uses the Solace SEMP v2 config API.

Usage:
  SEMP_USER=admin SEMP_PASS=admin python3 create_rdps.py \
      --semp-url http://solace.example.com:8080 --vpn default --dry-run
"""
import argparse
import getpass
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

QUEUE_PREFIX = "q.odoo.v1.asw.southpark.production.operationsschedule."

# (RDP name, queue name suffix, Camunda webhook context)
RDPS = [
    ("rdp.camunda.kanoa.process", "process", "b2mml-operationsschedule-process"),
    ("rdp.camunda.kanoa.change", "change", "b2mml-operationsschedule-change"),
    ("rdp.camunda.kanoa.cancel", "cancel", "b2mml-operationsschedule-cancel"),
    ("rdp.camunda.odoo.acknowledge", "acknowledge", "b2mml-operationsschedule-acknowledge"),
    ("rdp.camunda.odoo.respond", "respond", "b2mml-operationsschedule-respond"),
    ("rdp.camunda.odoo.confirm", "confirm", "b2mml-operationsschedule-confirm"),
]

IDENTITY_KEYS = {"msgVpnName", "restDeliveryPointName", "restConsumerName", "queueBindingName"}


def quote(name):
    return urllib.parse.quote(name, safe="")


class Semp:
    def __init__(self, base_url, user, password):
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.base = base_url.rstrip("/")
        self.headers = {"Authorization": f"Basic {token}", "Content-Type": "application/json"}

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, method=method, headers=self.headers, data=data)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as err:
            try:
                return err.code, json.load(err)
            except ValueError:
                return err.code, {}


def error_text(payload):
    error = payload.get("meta", {}).get("error", {})
    return error.get("description") or error.get("status") or "no detail returned"


def clean(attributes):
    return {k: v for k, v in attributes.items() if k not in IDENTITY_KEYS and v not in ("", None)}


def read_template(semp, vpn, name):
    root = f"/SEMP/v2/config/msgVpns/{quote(vpn)}/restDeliveryPoints/{quote(name)}"
    status, rdp = semp.call("GET", root)
    if status != 200:
        sys.exit(f"Template RDP '{name}' not found: {error_text(rdp)}")
    status, consumers = semp.call("GET", root + "/restConsumers")
    status2, bindings = semp.call("GET", root + "/queueBindings")
    if status != 200 or status2 != 200 or not consumers["data"] or not bindings["data"]:
        sys.exit(f"Template RDP '{name}' needs one REST consumer and one queue binding")
    return rdp["data"], consumers["data"][0], bindings["data"][0]


def ensure(semp, collection, name_key, name, attributes, dry_run):
    """Creates the object unless it already exists."""
    status, _ = semp.call("GET", f"{collection}/{quote(name)}")
    if status == 200:
        print(f"  exists   {name}")
        return
    if dry_run:
        print(f"  would create {name}: {json.dumps(attributes)}")
        return
    status, payload = semp.call("POST", collection, {name_key: name, **attributes})
    if status != 200:
        sys.exit(f"Could not create {name}: {error_text(payload)}")
    print(f"  created  {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--semp-url", default=os.environ.get("SEMP_URL", "http://localhost:8080"))
    parser.add_argument("--vpn", default=os.environ.get("SOLACE_VPN", "default"))
    parser.add_argument("--user", default=os.environ.get("SEMP_USER", "admin"))
    parser.add_argument("--password", default=os.environ.get("SEMP_PASS"))
    parser.add_argument("--template", default="rdp.camunda.odoo.process",
                        help="existing RDP whose REST consumer and queue binding settings are copied")
    parser.add_argument("--no-enable", action="store_true", help="leave the new RDPs disabled")
    parser.add_argument("--dry-run", action="store_true", help="show what would be created without changing anything")
    args = parser.parse_args()

    password = args.password or getpass.getpass(f"SEMP password for {args.user}: ")
    semp = Semp(args.semp_url, args.user, password)
    rdp_attrs, consumer, binding = read_template(semp, args.vpn, args.template)

    target_prefix = binding.get("postRequestTarget", "/inbound/x").rsplit("/", 1)[0]
    vpn_path = f"/SEMP/v2/config/msgVpns/{quote(args.vpn)}"

    for rdp_name, queue_suffix, webhook in RDPS:
        queue = QUEUE_PREFIX + queue_suffix
        print(f"{rdp_name}  <-  {queue}  ->  {target_prefix}/{webhook}")
        rdp_path = f"{vpn_path}/restDeliveryPoints"
        ensure(semp, rdp_path, "restDeliveryPointName", rdp_name,
               {**clean(rdp_attrs), "enabled": False}, args.dry_run)
        ensure(semp, f"{rdp_path}/{quote(rdp_name)}/restConsumers", "restConsumerName",
               consumer["restConsumerName"], clean(consumer), args.dry_run)
        ensure(semp, f"{rdp_path}/{quote(rdp_name)}/queueBindings", "queueBindingName", queue,
               {**clean(binding), "postRequestTarget": f"{target_prefix}/{webhook}"}, args.dry_run)
        if not args.no_enable and not args.dry_run:
            status, payload = semp.call("PATCH", f"{rdp_path}/{quote(rdp_name)}", {"enabled": True})
            if status != 200:
                sys.exit(f"Could not enable {rdp_name}: {error_text(payload)}")
            print(f"  enabled  {rdp_name}")


if __name__ == "__main__":
    main()
