#!/usr/bin/env python3
"""URL Shortener — Convert long URLs into short links with click statistics.

Architecture
------------
This module is the **service layer**: pure functions that own the data
and the rules. They raise :class:`ShortenerError` on bad input or a missing
record instead of printing or exiting, so the command-line app and the
Flask web app (``app.py``) can both use them.

Records are stored in ``links.json`` next to this file. Standard library
only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "links.json")

# Field specs drive validation, the CLI and the web forms.
# kind: str | text | int | float | date | choice | bool | email | url
FIELDS = [{'name': 'url', 'label': 'Long URL', 'kind': 'url', 'required': True}, {'name': 'code', 'label': 'Custom short code', 'kind': 'str', 'required': False}, {'name': 'title', 'label': 'Title', 'kind': 'str', 'required': False}, {'name': 'clicks', 'label': 'Clicks', 'kind': 'int', 'required': False, 'min': 0, 'default': 0}]
STATUS_FIELD = None
STATUSES = []


class ShortenerError(ValueError):
    """Raised when an operation is invalid (bad input, missing record)."""


def load_all() -> list[dict]:
    """Load all records from :data:`DATA_FILE` (empty list if missing)."""
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: {DATA_FILE} is corrupted; starting with an "
                  "empty list.", file=sys.stderr)
            return []
    return data if isinstance(data, list) else []


def save_all(records: list[dict]) -> None:
    """Persist ``records`` to :data:`DATA_FILE` as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def next_id(records: list[dict]) -> int:
    """Return the next free id for ``records``."""
    return max((r["id"] for r in records), default=0) + 1


def find(records: list[dict], record_id: int) -> dict | None:
    """Return the record with ``record_id``, or ``None``."""
    for record in records:
        if record["id"] == record_id:
            return record
    return None


def field_spec(name: str) -> dict | None:
    """Return the field spec for ``name``, or ``None``."""
    for spec in FIELDS:
        if spec["name"] == name:
            return spec
    return None


def clean_value(spec: dict, raw, partial: bool = False):
    """Validate and normalise one raw value against ``spec``.

    Returns the cleaned value, or ``None`` when the value is empty and
    the field is not required. Raises :class:`ShortenerError` on bad input.
    """
    name, kind = spec["name"], spec["kind"]
    label = spec.get("label", name)
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        if "default" in spec:
            return spec["default"]
        if spec.get("required") and not partial:
            raise ShortenerError(f"{label} is required.")
        return spec.get("default")
    if kind in ("str", "text"):
        value = str(raw).strip()
        if spec.get("required") and not value:
            raise ShortenerError(f"{label} is required.")
        return value
    if kind == "int":
        try:
            value = int(raw)
        except (TypeError, ValueError):
            raise ShortenerError(f"{label} must be a whole number, got {raw!r}.")
        if spec.get("min") is not None and value < spec["min"]:
            raise ShortenerError(f"{label} must be at least {spec['min']}.")
        return value
    if kind == "float":
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise ShortenerError(f"{label} must be a number, got {raw!r}.")
        if spec.get("min") is not None and value < spec["min"]:
            raise ShortenerError(f"{label} must be at least {spec['min']}.")
        return round(value, 2)
    if kind == "date":
        try:
            return datetime.strptime(str(raw).strip(), "%Y-%m-%d").date().isoformat()
        except ValueError:
            raise ShortenerError(f"{label} must be a date as YYYY-MM-DD, got {raw!r}.")
    if kind == "choice":
        value = str(raw).strip()
        if value not in spec["choices"]:
            raise ShortenerError(f"{label} must be one of "
                          f"{', '.join(spec['choices'])}, got {value!r}.")
        return value
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        return str(raw).lower() in ("1", "true", "yes", "on")
    if kind == "email":
        value = str(raw).strip()
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ShortenerError(f"{label} must be a valid email address, got {value!r}.")
        return value
    if kind == "url":
        value = str(raw).strip()
        if not value.startswith(("http://", "https://")):
            raise ShortenerError(f"{label} must start with http:// or https://, "
                          f"got {value!r}.")
        return value
    return raw


def validate(data: dict, partial: bool = False) -> dict:
    """Validate ``data`` against :data:`FIELDS` and return cleaned values.

    Unknown keys are ignored. With ``partial=True`` only the keys
    present are validated (for edits).
    """
    cleaned = {}
    for spec in FIELDS:
        if spec["name"] in data:
            cleaned[spec["name"]] = clean_value(spec, data[spec["name"]],
                                                partial=partial)
        elif not partial:
            cleaned[spec["name"]] = clean_value(spec, None)
    return cleaned


def _record_defaults(record: dict, records: list[dict]) -> dict:
    """Extra defaults applied to a new record (overridden by extras)."""
    return {}


def add_record(data: dict) -> dict:
    """Validate ``data``, create a record, persist it and return it."""
    cleaned = validate(data)
    records = load_all()
    record = {"id": next_id(records), **cleaned,
              "created": date.today().isoformat()}
    record.update(_record_defaults(record, records))
    records.append(record)
    save_all(records)
    return record


def list_records(search: str = "", status: str = "", **filters) -> list[dict]:
    """Return records filtered by search text, status and field filters.

    ``search`` matches any string field case-insensitively; ``status``
    filters on :data:`STATUS_FIELD`; extra ``filters`` match exact
    field values (empty values are ignored).
    """
    records = load_all()
    if STATUS_FIELD and status:
        if status not in STATUSES:
            raise ShortenerError(f"Invalid status {status!r}: expected one of "
                          f"{', '.join(STATUSES)}.")
        records = [r for r in records if r.get(STATUS_FIELD) == status]
    for key, value in filters.items():
        if value in (None, ""):
            continue
        if key.startswith("min_"):
            field = key[4:]
            records = [r for r in records
                       if (r.get(field) is not None
                           and float(r.get(field)) >= float(value))]
        elif key.startswith("max_"):
            field = key[4:]
            records = [r for r in records
                       if (r.get(field) is not None
                           and float(r.get(field)) <= float(value))]
        else:
            records = [r for r in records if str(r.get(key, "")) == str(value)]
    if search:
        needle = search.strip().lower()
        def matches(record):
            for spec in FIELDS:
                if spec["kind"] in ("str", "text", "choice", "email", "url"):
                    if needle in str(record.get(spec["name"], "")).lower():
                        return True
            return False
        records = [r for r in records if matches(r)]
    return records


def update_record(record_id: int, data: dict) -> dict:
    """Update a record with the validated fields in ``data``."""
    records = load_all()
    record = find(records, record_id)
    if record is None:
        raise ShortenerError(f"No record with id {record_id}.")
    cleaned = validate(data, partial=True)
    changed = [k for k, v in cleaned.items() if v is not None]
    if not changed:
        raise ShortenerError("Nothing to change — pass at least one field to update.")
    for key in changed:
        record[key] = cleaned[key]
    save_all(records)
    return record


def delete_record(record_id: int) -> dict:
    """Delete a record and return it."""
    records = load_all()
    record = find(records, record_id)
    if record is None:
        raise ShortenerError(f"No record with id {record_id}.")
    records.remove(record)
    save_all(records)
    return record


def get_record(record_id: int) -> dict:
    """Return one record or raise :class:`ShortenerError` when missing."""
    record = find(load_all(), record_id)
    if record is None:
        raise ShortenerError(f"No record with id {record_id}.")
    return record


def stats() -> dict:
    """Return ``{"total", ...}`` counts, including one per status."""
    records = load_all()
    result: dict = {"total": len(records)}
    if STATUS_FIELD:
        for status in STATUSES:
            result[status] = sum(1 for r in records
                                 if r.get(STATUS_FIELD) == status)
    return result


def format_record(record: dict) -> str:
    """Render one record as a multi-line string for the command line."""
    lines = [f"[{record['id']}]"]
    for spec in FIELDS:
        value = record.get(spec["name"], "-")
        if isinstance(value, list):
            value = f"{len(value)} item(s)"
        lines.append(f"    {spec.get('label', spec['name'])}: {value}")
    return "\n".join(lines)



import random
import string

CODE_ALPHABET = string.ascii_letters + string.digits


def generate_code(records: list[dict], length: int = 6) -> str:
    """Return a random short code not already in use."""
    used = {r.get("code") for r in records}
    while True:
        code = "".join(random.choice(CODE_ALPHABET) for _ in range(length))
        if code not in used:
            return code


def _record_defaults(record: dict, records: list[dict]) -> dict:
    """Auto-generate a code, and reject a duplicate custom code."""
    code = (record.get("code") or "").strip()
    if code:
        if any(r.get("code") == code for r in records):
            raise ShortenerError(f"Short code {code!r} is already taken.")
        record["code"] = code
    else:
        record["code"] = generate_code(records)
    return {}


def shorten(url: str, code: str = "", title: str = "") -> dict:
    """Shorten ``url`` (optional custom ``code``) and return the link."""
    return add_record({"url": url, "code": code, "title": title})


def resolve(code: str) -> str | None:
    """Return the long URL for ``code`` and count the click, or None."""
    records = load_all()
    for record in records:
        if record.get("code") == code:
            record["clicks"] = int(record.get("clicks") or 0) + 1
            save_all(records)
            return record["url"]
    return None


def top_links(limit: int = 5) -> list[dict]:
    """Return the most-clicked links, most clicks first."""
    return sorted(load_all(), key=lambda r: int(r.get("clicks") or 0),
                  reverse=True)[:limit]


def total_clicks() -> int:
    """Return the total clicks across all links."""
    return sum(int(r.get("clicks") or 0) for r in load_all())


def index_extra() -> dict:
    """Extra context for the dashboard: totals and top links."""
    return {"total_clicks": total_clicks(), "top_links": top_links()}



# ---------------------------------------------------------------------------
# Command-line wrappers
# ---------------------------------------------------------------------------

def cmd_add(args: argparse.Namespace) -> int:
    """Add a record from parsed CLI arguments."""
    try:
        data = {spec["name"]: getattr(args, spec["name"], None)
                for spec in FIELDS}
        record = add_record(data)
    except ShortenerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Added [{record['id']}].")
    print(format_record(record))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """List records from parsed CLI arguments."""
    try:
        kwargs = {}
        if STATUS_FIELD:
            kwargs["status"] = args.status or ""
        for spec in FIELDS:
            if spec["kind"] == "choice" and spec["name"] != STATUS_FIELD:
                value = getattr(args, spec["name"], None)
                if value:
                    kwargs[spec["name"]] = value
        records = list_records(search=args.search or "", **kwargs)
    except ShortenerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not records:
        print("No records found.")
        return 0
    for record in records:
        print(format_record(record))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Show one record from parsed CLI arguments."""
    try:
        record = get_record(args.id)
    except ShortenerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(format_record(record))
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    """Edit a record from parsed CLI arguments."""
    data = {spec["name"]: getattr(args, spec["name"], None)
            for spec in FIELDS
            if getattr(args, spec["name"], None) is not None}
    try:
        record = update_record(args.id, data)
    except ShortenerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Updated [{record['id']}].")
    print(format_record(record))
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Delete a record from parsed CLI arguments."""
    try:
        record = delete_record(args.id)
    except ShortenerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Deleted [{record['id']}].")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """Print record statistics."""
    result = stats()
    for key, value in result.items():
        print(f"{key}: {value}")
    return 0



def cmd_shorten(args: argparse.Namespace) -> int:
    """Shorten a URL from parsed CLI arguments."""
    try:
        link = shorten(args.url, args.code or "", args.title or "")
    except ShortenerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Short code: {link['code']} -> {link['url']}")
    return 0


def cmd_top(args: argparse.Namespace) -> int:
    """Show the most-clicked links from parsed CLI arguments."""
    links = top_links()
    if not links:
        print("No links yet.")
        return 0
    for link in links:
        print(f"  {link['code']} — {link['clicks']} click(s): {link['url']}")
    print(f"Total clicks: {total_clicks()}")
    return 0



def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="shortener.py", description="URL Shortener — Convert long URLs into short links with click statistics.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add a new record.")
    for spec in FIELDS:
        kwargs: dict = {"help": spec.get("label", spec["name"])}
        if spec["kind"] == "choice":
            kwargs["choices"] = spec["choices"]
        if not spec.get("required"):
            kwargs["default"] = None
        if spec["kind"] == "bool":
            kwargs["action"] = "store_true"
            kwargs.pop("default", None)
            kwargs["default"] = None
        p_add.add_argument(f"--{spec['name'].replace('_', '-')}", **kwargs)
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="List records.")
    p_list.add_argument("--search", default="", help="Search text.")
    if STATUS_FIELD:
        p_list.add_argument("--status", choices=STATUSES, default=None,
                            help="Filter by status.")
    for spec in FIELDS:
        if spec["kind"] == "choice" and spec["name"] != STATUS_FIELD:
            p_list.add_argument(f"--{spec['name'].replace('_', '-')}",
                                choices=spec["choices"], default=None,
                                help=f"Filter by {spec.get('label', spec['name'])}.")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show one record.")
    p_show.add_argument("id", type=int, help="Record id.")
    p_show.set_defaults(func=cmd_show)

    p_edit = sub.add_parser("edit", help="Edit a record.")
    p_edit.add_argument("id", type=int, help="Record id.")
    for spec in FIELDS:
        kwargs = {"help": f"New {spec.get('label', spec['name'])}.",
                  "default": None}
        if spec["kind"] == "choice":
            kwargs["choices"] = spec["choices"]
        if spec["kind"] == "bool":
            kwargs["action"] = "store_true"
        p_edit.add_argument(f"--{spec['name'].replace('_', '-')}", **kwargs)
    p_edit.set_defaults(func=cmd_edit)

    p_delete = sub.add_parser("delete", help="Delete a record.")
    p_delete.add_argument("id", type=int, help="Record id.")
    p_delete.set_defaults(func=cmd_delete)

    p_stats = sub.add_parser("stats", help="Show statistics.")
    p_stats.set_defaults(func=cmd_stats)

    
    p_sh = sub.add_parser("shorten", help="Shorten a URL.")
    p_sh.add_argument("url", help="The long URL.")
    p_sh.add_argument("--code", default="", help="Custom short code.")
    p_sh.add_argument("--title", default="", help="Link title.")
    p_sh.set_defaults(func=cmd_shorten)

    p_top = sub.add_parser("top", help="Show the most-clicked links.")
    p_top.set_defaults(func=cmd_top)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
