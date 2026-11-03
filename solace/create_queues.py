#!/usr/bin/env python3
"""Creates the nine queues this integration uses, each with its topic subscription.

  q.odoo.v1.manufacturing.productionorder.{add,update,cancel}
      subscribe to Odoo/v1/Manufacturing/ProductionOrder/{Add,Update,Cancel}
  q.odoo.v1.asw.southpark.production.operationsschedule.{process,change,cancel,acknowledge,respond,confirm}
      subscribe to Odoo/v1/ASW/Southpark/Production/OperationsSchedule/{Process,Change,Cancel,Acknowledge,Respond,Confirm}

Queues and subscriptions that already exist are left unchanged, so the script can be run again
safely; a missing subscription is added to an existing queue. Every queue is durable and exclusive,
has no maximum redelivery count and no time to live, and names a dead message queue. Uses the
Solace SEMP v2 config API.

Usage:
  SEMP_USER=admin SEMP_PASS=admin python3 create_queues.py \
      --semp-url http://solace.example.com:8080 --vpn default --dry-run
"""
import argparse
import base64
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

RAW = "q.odoo.v1.manufacturing.productionorder."
B2MML = "q.odoo.v1.asw.southpark.production.operationsschedule."

# (queue name, topic subscription)
QUEUES = [
    (RAW + "add", "Odoo/v1/Manufacturing/ProductionOrder/Add"),
    (RAW + "update", "Odoo/v1/Manufacturing/ProductionOrder/Update"),
    (RAW + "cancel", "Odoo/v1/Manufacturing/ProductionOrder/Cancel"),
] + [
    (B2MML + verb.lower(), "Odoo/v1/ASW/Southpark/Production/OperationsSchedule/" + verb)
    for verb in ("Process", "Change", "Cancel", "Acknowledge", "Respond", "Confirm")
]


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
        except urllib.error.URLError as err:
            sys.exit(f"{method} {path} failed: {err.reason}")


def error_text(payload):
    error = payload.get("meta", {}).get("error", {})
    return error.get("description") or error.get("status") or "no detail returned"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--semp-url", default=os.environ.get("SEMP_URL", "http://localhost:8080"))
    parser.add_argument("--vpn", default=os.environ.get("SOLACE_VPN", "default"))
    parser.add_argument("--user", default=os.environ.get("SEMP_USER", "admin"))
    parser.add_argument("--password", default=os.environ.get("SEMP_PASS"))
    parser.add_argument("--spool-quota", type=int, default=1000,
                        help="maximum spool usage per queue in MB (default 1000; the message VPN has its own limit)")
    parser.add_argument("--dead-msg-queue", default="#DEAD_MSG_QUEUE",
                        help="dead message queue named by every queue (default #DEAD_MSG_QUEUE)")
    parser.add_argument("--dry-run", action="store_true", help="show what would be created without changing anything")
    args = parser.parse_args()

    password = args.password or getpass.getpass(f"SEMP password for {args.user}: ")
    semp = Semp(args.semp_url, args.user, password)
    vpn_path = f"/SEMP/v2/config/msgVpns/{quote(args.vpn)}"

    for name, topic in QUEUES:
        queue_path = f"{vpn_path}/queues/{quote(name)}"
        status, _ = semp.call("GET", queue_path)
        if status == 200:
            print(f"  exists   {name}")
        elif args.dry_run:
            print(f"  would create {name}")
        else:
            status, payload = semp.call("POST", f"{vpn_path}/queues", {
                "queueName": name,
                "accessType": "exclusive",
                "permission": "delete",
                "ingressEnabled": True,
                "egressEnabled": True,
                "maxMsgSpoolUsage": args.spool_quota,
                "maxRedeliveryCount": 0,
                "maxTtl": 0,
                "respectTtlEnabled": False,
                "deadMsgQueue": args.dead_msg_queue,
            })
            if status != 200:
                sys.exit(f"Could not create {name}: {error_text(payload)}")
            print(f"  created  {name}")

        sub_path = f"{queue_path}/subscriptions/{quote(topic)}"
        status, _ = semp.call("GET", sub_path)
        if status == 200:
            print(f"    subscription exists   {topic}")
        elif args.dry_run:
            print(f"    would subscribe       {topic}")
        else:
            status, payload = semp.call("POST", f"{queue_path}/subscriptions", {"subscriptionTopic": topic})
            if status != 200:
                sys.exit(f"Could not add subscription {topic} to {name}: {error_text(payload)}")
            print(f"    subscribed            {topic}")


if __name__ == "__main__":
    main()
