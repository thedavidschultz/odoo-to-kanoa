{
    'name': 'Solace Bridge - Manufacturing Order Lifecycle Events',
    'version': '16.0.8.0.0',
    'summary': 'Publishes Manufacturing Order Add, Update and Cancel events to Solace and shows the MES sync result.',
    'description': """
Solace Bridge - Manufacturing Order Lifecycle Events
======================================================

Publishes Manufacturing Order Add, Update and Cancel events to Solace
PubSub+ REST Messaging endpoints, and shows the result of the MES
synchronization on the order.

* Add: the first time an order leaves draft.
* Update: a watched field changes on a released order, or the order is
  marked done.
* Cancel: a released order is cancelled.

Nothing is published while an order is in draft. The payload is raw
order data; the receiver shapes it into its own data contract.

A failed publish never blocks the user's save. It is logged and
reported on the order as a failure status, a chatter note and a
notification to the order's followers.

Adds solace_sync_status to mrp.production, shown as a badge on the
Manufacturing Order form, and the methods solace_sync_result and
solace_sync_result_by_name for an external system to record a result.

See README.md for the system parameters to configure.
""",
    'category': 'Manufacturing',
    'author': 'Amárach StackWorks',
    'website': 'https://amarach.io',
    'license': 'LGPL-3',
    'depends': ['mrp'],
    'data': [
        'views/mrp_production_views.xml',
    ],
    'installable': True,
    'application': False,
}
