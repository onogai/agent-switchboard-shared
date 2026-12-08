# Switchboard Shared

Small reusable Python functions shared by Switchboard Installer and its add-ons. No dependency on Core, no application framework, no third-party runtime dependencies.

## Deployment

`deployment.py` contains the instance name and five deployment parameters, private files and bearer credentials, Docker project ownership and shared-network aliases, and simple Compose helpers. Applications own their internal topology, state layout, credentials policy and migrations. The Switchboard installer owns inventory, revision selection, lifecycle and registration. Do not put either application's policy in this module.

Consumers pin this repository as a Git submodule at `switchboard_shared/`. This makes the Python package available directly from the consumer checkout without pip, a global installation, or a runtime download. Initialize submodules when fetching a revision. Update the gitlink explicitly to upgrade. Optional ordinary Python installation: `python -m pip install .`.

Tests: `python -m pip install .` then `python -m unittest discover -s tests -v`.

No checkpoint, MCP or storage framework is included in this initial module.
