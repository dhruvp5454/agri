"""Regenerate `docs/database-schema.md` from the live model registry.

The schema reference is generated, not hand-written, so it cannot silently drift from
`models.py`. Run it after adding or renaming any model field:

    python generate_schema_doc.py        # from backend/
"""
from __future__ import annotations

import io
import os
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.apps import apps  # noqa: E402  (needs django.setup() first)
from django.db import models as dm  # noqa: E402

#: Documentation order: account and farm records first, services next, platform last.
APP_ORDER = [
    "core", "accounts", "farms", "crops", "soil", "weather", "irrigation", "calendar_tasks",
    "recommendations", "disease_detection", "assistant", "market_prices", "marketplace",
    "orders", "equipment", "farm_finance", "analytics", "schemes", "learning", "community",
    "consultations", "notifications", "reports", "logistics", "warehouse", "cooperatives",
    "field_operations", "support", "insurance", "traceability", "planning", "copilot",
    "action_planner", "farm_twin", "offline", "audit", "adminpanel", "dashboards",
]

OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "database-schema.md"


def _field_row(field) -> str:
    kind = field.get_internal_type() if hasattr(field, "get_internal_type") else type(field).__name__
    note = ""
    if field.is_relation:
        related = getattr(field, "related_model", None)
        on_delete = getattr(field, "on_delete", None)
        note = f"-> `{related._meta.db_table}`" if related else "relation"
        if on_delete:
            note += f", on_delete={on_delete.__name__}"
    flags = []
    if getattr(field, "primary_key", False):
        flags.append("PK")
    if getattr(field, "null", False):
        flags.append("null")
    if getattr(field, "blank", False):
        flags.append("blank")
    if getattr(field, "unique", False):
        flags.append("unique")
    default = getattr(field, "default", None)
    if default not in (None, dm.NOT_PROVIDED) and not callable(default):
        flags.append(f"={default!r}")
    return f"| `{field.name}` | {kind} | {', '.join(flags) or '-'} | {note} |"


def render() -> str:
    out = io.StringIO()

    def w(line: str = "") -> None:
        out.write(line + "\n")

    w("# AgriSathi database schema")
    w()
    w("Generated from the live Django model registry, so it matches `backend/*/models.py` and the")
    w("migrations that create these tables. Regenerate with `python generate_schema_doc.py` from")
    w("`backend/` instead of editing rows by hand.")
    w()

    models_total = fields_total = 0
    for label in APP_ORDER:
        try:
            config = apps.get_app_config(label)
        except LookupError:
            continue
        app_models = list(config.get_models())
        if not app_models:
            continue
        w(f"\n## `{label}` - {len(app_models)} model(s)")
        w()
        for model in app_models:
            models_total += 1
            summary = (model.__doc__ or "").strip().split("\n")[0]
            w(f"### `{model.__name__}` -> table `{model._meta.db_table}`")
            if summary:
                w("")
                w(summary)
            w("")
            w("| field | type | flags | relation / note |")
            w("|---|---|---|---|")
            for field in model._meta.get_fields():
                if field.is_relation and not getattr(field, "column_exists", True):
                    continue          # reverse relations and M2M links have no column here
                fields_total += 1
                w(_field_row(field))
            indexes = [i.name for i in model._meta.indexes]
            constraints = [f"{type(c).__name__} `{c.name}`" for c in model._meta.constraints]
            if indexes or constraints:
                w("")
                if indexes:
                    w("Indexes: " + ", ".join(f"`{i}`" for i in indexes))
                if constraints:
                    w("Constraints: " + "; ".join(constraints))
            w()

    w("---")
    w()
    w(f"Totals: **{models_total} models**, **{fields_total} persisted fields**.")
    return out.getvalue()


if __name__ == "__main__":
    text = render()
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT} ({len(text)} chars)")
