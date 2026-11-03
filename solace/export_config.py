#!/usr/bin/env python3
"""Exports the Solace objects this integration uses to a JSON file.

Reads, through the SEMP v2 config API:
  - the message VPN settings,
  - the queues whose names match --queue-filter, each with its topic subscriptions,
  - the REST Delivery Points whose names match --rdp-filter, each with its REST consumers
    and queue bindings.

The file documents how a working broker is configured, and can be compared between environments
(diff) or kept under version control. Nothing is changed on the broker. Password attributes are
never returned by SEMP, and any attribute whose name contains "password" is removed from the
output as well.

Usage:
  SEMP_USER=admin SEMP_PASS=admin python3 export_config.py \
      --semp-url http://solace.example.com:8080 --vpn default --out solace-config.json
"""
import argparse
import base64
import fnmatch
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


def quote(name):
    return urllib.parse.quote(name, safe="")


class Semp:
    def __init__(self, base_url, user, password):
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.base = base_url.rstrip("/")
        self.headers = {"Authorization": f"Basic {token}", "Accept": "application/json"}

    def get(self, path):
        req = urllib.request.Request(path if path.startswith("http") else self.base + path,
                                     headers=self.headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            sys.exit(f"GET {path} failed: HTTP {err.code}")
        except urllib.error.URLError as err:
            sys.exit(f"GET {path} failed: {err.reason}")

    def list(self, path):
        """Returns every object in a collection, following SEMP paging."""
        items = []
        url = f"{path}?count=100"
        while url:
            page = self.get(url)
            items.extend(page.get("data", []))
            url = page.get("meta", {}).get("paging", {}).get("nextPageUri")
        return items


def strip_secrets(value):
    if isinstance(value, dict):
        return {k: strip_secrets(v) for k, v in value.items() if "password" not in k.lower()}
    if isinstance(value, list):
        return [strip_secrets(v) for v in value]
    return value


def matching(items, key, patterns):
    return [i for i in items if any(fnmatch.fnmatch(i[key], p) for p in patterns)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--semp-url", default=os.environ.get("SEMP_URL", "http://localhost:8080"))
    parser.add_argument("--vpn", default=os.environ.get("SOLACE_VPN", "default"))
    parser.add_argument("--user", default=os.environ.get("SEMP_USER", "admin"))
    parser.add_argument("--password", default=os.environ.get("SEMP_PASS"))
    parser.add_argument("--queue-filter", action="append", default=None,
                        help="queue name pattern to export (repeatable, default: q.odoo.*)")
    parser.add_argument("--rdp-filter", action="append", default=None,
                        help="RDP name pattern to export (repeatable, default: rdp.camunda.*)")
    parser.add_argument("--out", default="solace-config.json", help="output file (default: solace-config.json)")
    args = parser.parse_args()

    password = args.password or getpass.getpass(f"SEMP password for {args.user}: ")
    semp = Semp(args.semp_url, args.user, password)
    vpn_path = f"/SEMP/v2/config/msgVpns/{quote(args.vpn)}"

    result = {"msgVpn": semp.get(vpn_path)["data"], "queues": [], "restDeliveryPoints": []}

    queues = matching(semp.list(f"{vpn_path}/queues"), "queueName", args.queue_filter or ["q.odoo.*"])
    for queue in sorted(queues, key=lambda q: q["queueName"]):
        queue["subscriptions"] = [
            s["subscriptionTopic"]
            for s in semp.list(f"{vpn_path}/queues/{quote(queue['queueName'])}/subscriptions")
        ]
        result["queues"].append(queue)

    rdps = matching(semp.list(f"{vpn_path}/restDeliveryPoints"), "restDeliveryPointName",
                    args.rdp_filter or ["rdp.camunda.*"])
    for rdp in sorted(rdps, key=lambda r: r["restDeliveryPointName"]):
        root = f"{vpn_path}/restDeliveryPoints/{quote(rdp['restDeliveryPointName'])}"
        rdp["restConsumers"] = semp.list(f"{root}/restConsumers")
        rdp["queueBindings"] = semp.list(f"{root}/queueBindings")
        result["restDeliveryPoints"].append(rdp)

    with open(args.out, "w") as handle:
        json.dump(strip_secrets(result), handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(f"Wrote {args.out}\n")
    print(f"{'QUEUE':<68} SUBSCRIPTIONS")
    for queue in result["queues"]:
        print(f"{queue['queueName']:<68} {', '.join(queue['subscriptions']) or '(none)'}")
    print(f"\n{'RDP':<32} {'ENABLED':<8} QUEUE BINDING -> POST TARGET")
    for rdp in result["restDeliveryPoints"]:
        for binding in rdp["queueBindings"] or [{}]:
            print(f"{rdp['restDeliveryPointName']:<32} {str(rdp.get('enabled')):<8} "
                  f"{binding.get('queueBindingName', '(none)')} -> {binding.get('postRequestTarget', '')}")


if __name__ == "__main__":
    main()
