# -*- coding: utf-8 -*-
"""Publishes Manufacturing Order lifecycle events to Solace PubSub+.

Extends mrp.production so that once an order leaves draft, every
subsequent change to a tracked field is published as a JSON
notification to a Solace REST Messaging endpoint. Intended as the
Odoo-side leg of an event-driven integration with an MES: Odoo
publishes raw order data; a downstream orchestration layer is
responsible for transforming it into whatever data contract the MES
expects.
"""
import logging
import uuid
from datetime import datetime

import requests

from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 5.0

# Fields whose change is meaningful enough to publish an Update for.
WATCHED_FIELDS = {
    'date_planned_start',
    'date_planned_finished',
    'product_qty',
    'bom_id',
    'state',
}

# The state value representing an order not yet released. The MES only
# needs to know about Released manufacturing orders - nothing is
# published while an order remains in draft, including a change made
# purely within draft, or a cancellation of an order that never left
# draft (there is nothing on the MES side to update or cancel yet).
DRAFT_STATE = 'draft'

# States in which a change is worth publishing. Draft is included here
# only so the "before" snapshot can detect the moment a record FIRST
# leaves draft - that transition is published as Add (see write()
# below), not because edits made while still in draft are themselves
# worth publishing.
UPDATE_ELIGIBLE_STATES = ('draft', 'confirmed', 'progress', 'to_close')

# The state value representing cancellation. A transition into this
# state is published as its own distinct Cancel event, not folded into
# the generic Update path - see write() below.
CANCEL_STATE = 'cancel'

# User-facing sync status values, shown as a badge on the Manufacturing
# Order form. The wording is plain Create/Change/Cancel so an ERP user
# can read it without knowing how the integration works.
SYNC_STATUS_VALUES = [
    ('create_success', 'Create Success'),
    ('create_failure', 'Create Failure'),
    ('change_success', 'Change Success'),
    ('change_failure', 'Change Failure'),
    ('cancel_success', 'Cancel Success'),
    ('cancel_failure', 'Cancel Failure'),
]


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    solace_sync_status = fields.Selection(
        SYNC_STATUS_VALUES,
        string='MES Sync Status',
        copy=False,
        readonly=True,
        help=(
            "Result of the most recent attempt to synchronize this "
            "Manufacturing Order with the MES. Set by the orchestration "
            "layer through solace_sync_result_by_name(), and by this "
            "module when an event cannot be published to Solace. "
            "Blank until a sync has been attempted."
        ),
    )

    # ── Sync result write-back ──────────────────────────────────────────

    @api.model
    def solace_sync_result_by_name(self, name, status, error_message=False):
        """Record a sync result on the Manufacturing Order with the given name.

        Looks up the order by name and passes it to solace_sync_result().
        Logs a warning and returns False if no order has that name.
        """
        production = self.search([('name', '=', name)], limit=1)
        if not production:
            _logger.warning(
                "solace_sync_result_by_name: no Manufacturing Order named %s",
                name,
            )
            return False
        return production.solace_sync_result(status, error_message)

    def solace_sync_result(self, status, error_message=False):
        """Record a sync result on this Manufacturing Order.

        Sets the sync status badge. When error_message is given, also posts
        it as a chatter note and sends a sticky notification to each
        follower of the order.

        The status is always recorded. The note and the notifications are
        best effort: a failure in either is logged and does not undo the
        status or fail the call.
        """
        self.ensure_one()
        self.write({'solace_sync_status': status})

        if not error_message:
            return True

        label = dict(SYNC_STATUS_VALUES).get(status, status)

        # Odoo will not post a message for an author without an email
        # address, and the integration user often has none. Fall back to
        # the OdooBot partner so the note is always posted.
        author = self.env.user.partner_id
        if not author.email:
            author = self.env.ref('base.partner_root')

        try:
            with self.env.cr.savepoint():
                self.message_post(
                    body=_("%s: %s") % (label, error_message),
                    message_type='comment',
                    subtype_xmlid='mail.mt_note',
                    author_id=author.id,
                )
        except Exception:
            _logger.exception(
                "Could not post the sync result note on %s", self.display_name
            )

        try:
            for partner in self.message_partner_ids:
                self.env['bus.bus']._sendone(
                    partner,
                    'simple_notification',
                    {
                        'type': 'danger',
                        'title': _("MES sync failed - %s") % self.display_name,
                        'message': error_message,
                        'sticky': True,
                    },
                )
        except Exception:
            _logger.exception(
                "Could not send the sync result notification for %s",
                self.display_name,
            )
        return True

    # ── Update hook ─────────────────────────────────────────────────────
    #
    # There is no create() override. A new order starts in draft and
    # nothing is published while an order remains in draft. Add is
    # published from write(), when an order leaves draft for the first
    # time - the moment the order is released and the MES needs to know
    # about it.

    def write(self, vals):
        """Publish an Add/Update/Cancel notification for a watched
        field change, but only for orders that have left draft.

        An order's very first exit from draft is published as Add, not
        a generic Update - that is the moment the MES first learns this
        order exists. Nothing is published for a write that leaves an
        order still in draft, or that cancels an order that was still
        in draft when cancelled (nothing was ever sent to the MES for
        it, so there is nothing to update or cancel there). A
        transition into the cancel state, from a state other than
        draft, publishes as its own distinct Cancel event rather than a
        generic Update. Every other qualifying change on an
        already-released order publishes as a generic Update.

        A write only reaches this logic when all of the following hold:
        - at least one watched field is present in the write
        - the record was already in an update-eligible state before
          the write (see UPDATE_ELIGIBLE_STATES)
        - the formatted value actually changed, which guards against a
          write that re-sets an already-current value

        A publish failure never blocks the write. It is logged and
        reported on the order as a failure status, a chatter note and a
        notification to the order's followers (see _solace_publish).

        Note: a write spanning many records issues one HTTP call per
        changed record within a single transaction. This is adequate
        for low-volume use but should be revisited for bulk operations.
        """
        if self.env.context.get('solace_bridge_skip_write_hook'):
            return super().write(vals)

        if not (WATCHED_FIELDS & set(vals.keys())):
            return super().write(vals)

        before = {
            production.id: production._solace_snapshot()
            for production in self
            if production.state in UPDATE_ELIGIBLE_STATES
        }

        result = super().write(vals)

        for production in self:
            old_snapshot = before.get(production.id)
            if old_snapshot is None:
                continue
            new_snapshot = production._solace_snapshot()
            if new_snapshot == old_snapshot:
                continue

            old_state = old_snapshot['state']
            new_state = new_snapshot['state']

            if old_state == DRAFT_STATE:
                if new_state in (DRAFT_STATE, CANCEL_STATE):
                    # Still draft, or cancelled without ever leaving
                    # draft - nothing was ever released to the MES, so
                    # there is nothing to publish.
                    continue
                # First time leaving draft - the real "released" event.
                production._solace_publish_add()
                continue

            if new_state == CANCEL_STATE:
                production._solace_publish_cancel()
            else:
                production._solace_publish_update()

        return result

    # ── Cancel hook ─────────────────────────────────────────────────────

    def action_cancel(self):
        """Cancel the Manufacturing Order(s) and publish a Cancel
        notification for each, explicitly - but only for orders that
        had already left draft before being cancelled.

        A cancellation through action_cancel() does not reliably reach
        write() as a change to 'state', so this override publishes the
        Cancel event itself. It suppresses the generic detection in
        write() through the context, so a cancellation is never
        published twice.

        The state is captured before calling super() so that an order
        cancelled while still in draft is recognised: nothing was ever
        sent to the MES for it, so nothing is published.
        """
        was_draft = {production.id: production.state == DRAFT_STATE for production in self}

        result = super(
            MrpProduction, self.with_context(solace_bridge_skip_write_hook=True)
        ).action_cancel()

        for production in self:
            if was_draft.get(production.id):
                continue
            production._solace_publish_cancel()

        return result

    # ── Mark as Done hook ────────────────────────────────────────────────

    def button_mark_done(self):
        """Mark the Manufacturing Order(s) as done and publish an
        Update notification for each, explicitly.

        Like action_cancel(), button_mark_done() does not reliably reach
        write() as a change to 'state', so this override publishes the
        event itself and suppresses the generic detection in write()
        through the context.

        Completion is published as an ordinary Update. No draft check is
        needed: Mark as Done is only available on an order that has
        already left draft, and so has already been published as Add.
        """
        result = super(
            MrpProduction, self.with_context(solace_bridge_skip_write_hook=True)
        ).button_mark_done()
        for production in self:
            production._solace_publish_update()
        return result

    def _solace_publish_add(self):
        """Publish an Add notification for an order's first exit from draft."""
        self._solace_publish('solace_bridge.rest_create_url', 'Add')

    def _solace_publish_update(self):
        """Publish an Update notification for a changed order.

        Uses the same payload contract as Add - see _solace_build_payload.
        Add, Update, and Cancel are distinguished by destination topic
        only; the payload itself carries current state, not a diff. Any
        change-detection or comparison logic a consumer needs is that
        consumer's responsibility, not something Odoo pre-computes on
        its behalf.
        """
        self._solace_publish('solace_bridge.rest_update_url', 'Update')

    def _solace_publish_cancel(self):
        """Publish a Cancel notification for an order transitioning
        into the cancel state.

        Cancel has its own event type and destination topic, separate
        from Update, so Create, Change and Cancel are three distinct
        events on the wire.
        """
        self._solace_publish('solace_bridge.rest_cancel_url', 'Cancel')

    def _solace_publish(self, url_param, event_label):
        """Publish the current order payload to the given Solace endpoint.

        Shared by Add, Update, and Cancel - only the destination System
        Parameter and the log label differ.
        """
        self.ensure_one()

        icp = self.env['ir.config_parameter'].sudo()
        url = icp.get_param(url_param)
        if not url:
            _logger.warning(
                "%s is not set - skipping Solace %s publish for "
                "Manufacturing Order %s", url_param, event_label, self.name,
            )
            return

        username = icp.get_param('solace_bridge.rest_username')
        password = icp.get_param('solace_bridge.rest_password')
        timeout = float(icp.get_param('solace_bridge.rest_timeout') or DEFAULT_TIMEOUT)

        payload = self._solace_build_payload()
        auth = (username, password) if username else None

        try:
            response = requests.post(
                url,
                json=payload,
                auth=auth,
                timeout=timeout,
                headers={'Content-Type': 'application/json'},
            )
            response.raise_for_status()
            _logger.info(
                "Published %s for Manufacturing Order %s to Solace "
                "(HTTP %s)", event_label, self.name, response.status_code,
            )
        except requests.exceptions.RequestException as err:
            _logger.error(
                "Failed to publish %s for Manufacturing Order %s to "
                "Solace: %s", event_label, self.name, err,
            )
            # No downstream system knows about this event, so report it
            # on the order: the failure badge, a chatter note and a
            # notification to its followers. This is a local write and
            # does not depend on Solace.
            failure_status = {
                'Add': 'create_failure',
                'Update': 'change_failure',
                'Cancel': 'cancel_failure',
            }.get(event_label)
            if failure_status:
                if isinstance(err, requests.exceptions.Timeout):
                    reason = _("the connection timed out")
                elif isinstance(err, requests.exceptions.ConnectionError):
                    reason = _("the connection failed")
                else:
                    reason = str(err)[:200]
                try:
                    self.solace_sync_result(
                        failure_status,
                        _("Could not publish the %s event to Solace (%s). "
                          "The Manufacturing Order was not sent to the "
                          "MES.") % (event_label, reason),
                    )
                except Exception:
                    _logger.exception(
                        "Could not record the publish failure on %s",
                        self.name,
                    )

    # ── Payload ─────────────────────────────────────────────────────────

    def _solace_snapshot(self):
        """Return a formatted snapshot of the watched fields.

        Used both to build the outbound payload and for before/after
        comparison in write(), so values are consistently shaped
        wherever they're used.
        """
        self.ensure_one()
        bom = self.bom_id
        return {
            'date_planned_start': self._solace_format_datetime(self.date_planned_start),
            'date_planned_finished': self._solace_format_datetime(self.date_planned_finished),
            'product_qty': self.product_qty,
            'bom_id': [bom.id, bom.display_name] if bom else False,
            'state': self.state,
        }

    def _solace_build_payload(self):
        """Build the notification payload used by Add, Update, and Cancel.

        The payload is a thin, literal representation of the order's
        current state and is not shaped into any target data contract
        - that mapping is the responsibility of the downstream
        orchestration layer. All three event types share this same
        contract, differing only by destination topic; the payload
        carries current state, not a diff, so change-detection or
        comparison logic a consumer needs is that consumer's own
        responsibility.

        BODID is generated here, at the point each event originates,
        rather than in a downstream transformation step. Minting it at
        the source means a retry or redelivery of this same event
        anywhere downstream carries the same BODID, so retries remain
        distinguishable from genuine duplicate events.

        odoo_id carries this record's internal database id, distinct
        from id (the human-readable order reference). A downstream
        consumer that needs to write a result back onto this exact
        Odoo record - such as a sync status - can address it directly
        by odoo_id, without a separate name-based lookup.

        Only planned dates are included - at the point an order is
        released or changed in Odoo, no actual execution data exists
        yet, and reporting planned values under an "actual" key would
        misrepresent the order's state to downstream consumers.
        """
        self.ensure_one()
        return {
            'BODID': str(uuid.uuid4()),
            'workOrders': [{
                'id': self.name,
                'odoo_id': self.id,
                'display_name': self.display_name,
                **self._solace_snapshot(),
            }],
        }

    @staticmethod
    def _solace_format_datetime(value):
        """Format an Odoo Datetime field for the outbound payload.

        Returns Odoo's native string representation unchanged (space
        separator, no timezone designator) rather than converting to
        ISO 8601. Odoo's Datetime values are UTC by convention but the
        raw string carries no explicit marker; downstream consumers of
        this payload are expected to perform ISO 8601 conversion
        themselves, so that conversion logic lives in exactly one
        place rather than being duplicated.
        """
        if not value:
            return False
        if isinstance(value, datetime):
            return value.strftime('%Y-%m-%d %H:%M:%S')
        return value
