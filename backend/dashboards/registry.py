"""Workspace → dashboard-builder registry.

`dashboards/services.py` holds the five original workspaces, whose aggregates span most
of the database. Every workspace added later registers its own builder from the app that
owns the rows (`<app>/dashboard.py`), so adding a role never means editing a shared file
and never means two features fighting over the same function.

A builder is `build(user, today) -> {"metrics": [...], "focus": {...}}`. Values must come
from live queries over this installation's own rows - the registry has no place to put a
hardcoded number, which is the point.
"""
from __future__ import annotations

BUILDERS = {}


def metric(key, label, value, hint=""):
    return {"key": key, "label": label, "value": value, "hint": hint}


def register(role):
    """Decorate a builder with the Role it serves. Duplicate registrations are a bug."""

    def decorate(func):
        existing = BUILDERS.get(role)
        if existing is not None and existing is not func:
            raise RuntimeError(f"{role} already has a dashboard builder: {existing.__module__}")
        BUILDERS[role] = func
        return func

    return decorate


def builder_for(role):
    return BUILDERS.get(role)
