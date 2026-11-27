#!/usr/bin/env python3
"""URL Shortener — web UI (Flask).

Reuses the logic in shortener.py; this file only adds HTTP routes and pages.
Run it with:

    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
Set the PORT environment variable to use a different port.
The command-line app still works exactly as before: python3 shortener.py --help
"""

import os
import sys

from flask import Flask, flash, redirect, render_template, request, url_for

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import shortener as core

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key")

APP_NAME = "URL Shortener"
APP_TAGLINE = "Convert long URLs into short links with click statistics."

STATUS_BADGES = {}


@app.context_processor
def inject_globals():
    return {"app_name": APP_NAME, "app_tagline": APP_TAGLINE,
            "fields": core.FIELDS, "statuses": core.STATUSES,
            "status_field": core.STATUS_FIELD,
            "status_badges": STATUS_BADGES}


def _form_data():
    """Collect form values for every field in :data:`core.FIELDS`."""
    data = {}
    for spec in core.FIELDS:
        if spec["kind"] == "bool":
            data[spec["name"]] = request.form.get(spec["name"]) == "on"
        else:
            data[spec["name"]] = request.form.get(spec["name"], "")
    return data


def _badge(record):
    if not core.STATUS_FIELD:
        return "", ""
    value = record.get(core.STATUS_FIELD, "")
    return value, STATUS_BADGES.get(value, "gray")


@app.route("/")
def index():
    search = request.args.get("search", "")
    status = request.args.get("status", "")
    filters = {}
    for spec in core.FIELDS:
        if spec["kind"] == "choice" and spec["name"] != core.STATUS_FIELD:
            value = request.args.get(spec["name"], "")
            if value:
                filters[spec["name"]] = value
    for key in ("min_price", "max_price", "min_bedrooms"):
        value = request.args.get(key, "")
        if value:
            filters[key] = value
    try:
        records = core.list_records(search=search, status=status, **filters)
        statistics = core.stats()
    except core.ShortenerError as exc:
        flash(str(exc), "error")
        records, statistics = [], {"total": 0}
    rows = []
    for record in records:
        label, badge = _badge(record)
        rows.append({**record, "status_label": label, "status_badge": badge})
    extra = core.index_extra()
    context = {"records": rows, "stats": statistics, "search": search,
               "status": status, "filters": filters, "entity": "link",
               "plural": "links"}
    context.update(extra)
    return render_template("index.html", **context)


@app.route("/add", methods=["POST"])
def add():
    try:
        record = core.add_record(_form_data())
    except core.ShortenerError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Added record [{record['id']}].", "success")
    return redirect(url_for("index"))


@app.route("/edit/<int:record_id>")
def edit_form(record_id):
    try:
        record = core.get_record(record_id)
    except core.ShortenerError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return render_template("edit.html", record=record)


@app.route("/edit/<int:record_id>", methods=["POST"])
def edit(record_id):
    data = {k: v for k, v in _form_data().items()
            if not (isinstance(v, str) and v.strip() == "")}
    # Boolean fields: an unchecked box still means "set to False".
    for spec in core.FIELDS:
        if spec["kind"] == "bool":
            data[spec["name"]] = request.form.get(spec["name"]) == "on"
    try:
        core.update_record(record_id, data)
    except core.ShortenerError as exc:
        flash(str(exc), "error")
        return redirect(url_for("edit_form", record_id=record_id))
    flash(f"Updated record [{record_id}].", "success")
    return redirect(url_for("index"))


@app.route("/delete/<int:record_id>", methods=["POST"])
def delete(record_id):
    try:
        core.delete_record(record_id)
    except core.ShortenerError as exc:
        flash(str(exc), "error")
    else:
        flash(f"Deleted record [{record_id}].", "success")
    return redirect(url_for("index"))



@app.route("/<code>")
def follow(code):
    if code in ("favicon.ico", "robots.txt"):
        return "Not found", 404
    target = core.resolve(code)
    if target is None:
        flash(f"No short link with code {code!r}.", "error")
        return redirect(url_for("index"))
    return redirect(target)



if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port)
