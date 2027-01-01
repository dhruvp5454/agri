r"""Export AgriSathi's SQLite data into MongoDB.

AgriSathi's live database is SQLite (Django ORM). This script is the optional
MongoDB bridge: it reads Django models and writes one collection per model into a
Mongo database, preserving Django primary keys so the export can be re-run.

Usage (Windows PowerShell, from the `backend` folder):

    .\.venv\Scripts\Activate.ps1
    python export_to_mongo.py --uri mongodb://localhost:27017 --database agrisathi

Requires a running MongoDB server and `pymongo` (already in requirements.txt).
Add --drop to recreate collections from scratch, or --dry-run to count rows only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import django  # noqa: E402

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.core.serializers.json import DjangoJSONEncoder  # noqa: E402
from django.db import router  # noqa: E402

SKIP_APPS = {"contenttypes", "auth", "sessions", "admin"}


def _model_list(only):
    from django.apps import apps

    models = []
    wanted = {item.lower() for item in only} if only else None
    for model in apps.get_models():
        app_label = model._meta.app_label
        if app_label in SKIP_APPS:
            continue
        if wanted and app_label.lower() not in wanted and model._meta.label.lower() not in wanted:
            continue
        models.append(model)
    return models


def _value(field, obj):
    raw = getattr(obj, field.attname)
    if field.get_internal_type() == "FileField" and raw in (None, ""):
        return None
    return raw


def _upsert(doc):
    from pymongo import ReplaceOne

    return ReplaceOne({"_id": doc["_id"]}, doc, upsert=True)


def _serialize(model, batch_size):
    using = router.db_for_read(model) or "default"
    rows = []
    for obj in model.objects.using(using).all().iterator(chunk_size=batch_size):
        payload = {
            "_id": str(obj.pk),
            "app": model._meta.app_label,
            "model": model._meta.model_name,
            "fields": {field.name: _value(field, obj) for field in model._meta.concrete_fields},
        }
        rows.append(json.loads(json.dumps(payload, cls=DjangoJSONEncoder, default=str)))
    return rows


def export(uri, database, drop, only, batch_size, dry_run):
    try:
        from pymongo import MongoClient
    except ImportError:
        print("pymongo is not installed. Run: pip install pymongo", file=sys.stderr)
        return 2

    models = _model_list(only)
    if not models:
        print("No models matched the given filter.", file=sys.stderr)
        return 1

    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    if not dry_run:
        try:
            client.admin.command("ping")
        except Exception as exc:
            print(
                f"Cannot reach MongoDB at {uri}: {exc}\n"
                "Start MongoDB (e.g. 'mongod --dbpath <dir>') or pass a reachable --uri.",
                file=sys.stderr,
            )
            return 1

    db = client[database]
    total = 0
    report = []

    for model in models:
        collection_name = model._meta.label.replace(".", "_").lower()
        rows = _serialize(model, batch_size)
        if drop and not dry_run:
            db.drop_collection(collection_name)
        if rows and not dry_run:
            collection = db[collection_name]
            collection.create_index([("_id", 1)], unique=True)
            for start in range(0, len(rows), batch_size):
                collection.bulk_write([_upsert(doc) for doc in rows[start : start + batch_size]], ordered=False)
        total += len(rows)
        report.append((collection_name, len(rows)))

    print(f"{'collection':<34} rows")
    print("-" * 46)
    for name, count in report:
        print(f"{name:<34} {count}")
    print("-" * 46)
    print(f"total rows: {total}")
    print("(--dry-run: nothing was written)" if dry_run else f"exported to mongodb://{database}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export AgriSathi SQLite data to MongoDB")
    parser.add_argument("--uri", default="mongodb://localhost:27017", help="Mongo connection URI")
    parser.add_argument("--database", default="agrisathi", help="Target database name")
    parser.add_argument("--drop", action="store_true", help="Drop each collection before importing")
    parser.add_argument("--only", nargs="*", help="Restrict to app labels, e.g. farms crops")
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--dry-run", action="store_true", help="Count rows without writing")
    args = parser.parse_args(argv)
    return export(args.uri, args.database, args.drop, args.only, args.batch_size, args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
