# Switchboard Shared

Small reusable Python functions shared by Switchboard and its add-ons. No dependency on a running Core and no application framework.

The first module, `switchboard_shared.deployment`, covers repeated host-side deployment operations. Each add-on remains responsible for its own state, Compose topology, credentials and migrations.
