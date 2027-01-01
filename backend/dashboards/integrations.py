"""Registers the dashboard builders that live in their own apps.

`dashboards/services.py` builds the workspaces whose numbers span most of the database.
Each single-owner workspace (transport, storage, cooperative, field, support) registers
its builder inside its own app, so a new workspace never means editing a shared file.
Nothing imports those modules by accident, so they are imported once here - at app
ready(), when every model is loaded.
"""

WORKSPACE_INTEGRATIONS = (
    "logistics.dashboard",
    "warehouse.dashboard",
    "cooperatives.dashboard",
    "field_operations.dashboard",
    "support.dashboard",
)


def load():
    from importlib import import_module

    for module_name in WORKSPACE_INTEGRATIONS:
        import_module(module_name)
