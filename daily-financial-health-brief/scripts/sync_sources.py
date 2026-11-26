#!/usr/bin/env python3
"""Read three live Google Sheets and publish normalized CSVs and a draft brief."""

import argparse
import csv
from datetime import date, datetime, timezone
import fcntl
import io
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

from build_report import render_report


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "deliverables" / "normalized"
REPORT = OUTPUT.parent / "report.md"
COLUMNS = {
    "transactions": (
        "transaction_id date account category description amount currency status "
        "source source_version amount_status"
    ).split(),
    "budget": "period category budget_amount currency owner review_rule source source_version".split(),
    "revenue": "date source metric value currency source_version".split(),
}
COUNTS = {"enrolled_students", "past_due_accounts"}
MONEY_METRICS = {"collected_revenue", "outstanding_balance", "payment_plan_balance"}
NUMBER = re.compile(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?")


def fetch(url):
    parts = urlsplit(url)
    match = re.fullmatch(r"/spreadsheets/d/([\w-]+)(?:/edit)?/?", parts.path)
    if parts.scheme != "https" or parts.netloc != "docs.google.com" or not match:
        raise ValueError("expected a Google Sheets URL")
    gids = parse_qs(parts.query).get("gid", []) + parse_qs(parts.fragment).get("gid", [])
    if len(set(gids)) > 1 or any(not re.fullmatch(r"[0-9]+", gid) for gid in gids):
        raise ValueError("invalid or conflicting sheet tab ID")
    tab = f"gid={gids[0]}" if gids else "default tab"
    endpoint = f"https://docs.google.com/spreadsheets/d/{match[1]}/export?format=csv"
    if gids:
        endpoint += f"&{tab}"
    with urlopen(endpoint, timeout=20) as response:
        if response.headers.get_content_type() != "text/csv":
            raise ValueError("Google did not return CSV; check view-only access")
        content = response.read().decode("utf-8-sig")
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reader = csv.reader(io.StringIO(content, newline=""), strict=True)
    headers = next(reader, [])
    if len(set(headers)) != len(headers):
        raise ValueError("duplicate column names")
    roles = [role for role, columns in COLUMNS.items() if set(columns) <= set(headers)]
    if len(roles) != 1:
        raise ValueError("columns do not identify exactly one required source")
    role = roles[0]
    rows = []
    for row in reader:
        if not any(value.strip() for value in row):
            continue
        if len(row) != len(headers):
            raise ValueError(f"CSV line {reader.line_num}: wrong number of fields")
        fields = dict(zip(headers, row))
        rows.append((reader.line_num, {key: fields[key] for key in COLUMNS[role]}))
    if not rows:
        raise ValueError("source has no data rows")
    return role, match[1], tab, timestamp, rows


def number(value, field):
    value = value.strip()
    if not NUMBER.fullmatch(value):
        raise ValueError(f"{field} is not a valid number")
    return value.replace(",", "")


def validate(role, rows):
    seen = set()
    normalized = []
    for line, row in rows:
        try:
            optional = {"amount"} if role == "transactions" else set()
            if role == "revenue" and row["metric"] in COUNTS:
                optional.add("currency")
            for field, value in row.items():
                if field not in optional and not value.strip():
                    raise ValueError(f"{field} is blank")
            if role == "budget":
                if date.fromisoformat(row["period"] + "-01").isoformat()[:7] != row["period"]:
                    raise ValueError("period must be YYYY-MM")
                row["budget_amount"] = number(row["budget_amount"], "budget_amount")
            else:
                if date.fromisoformat(row["date"]).isoformat() != row["date"]:
                    raise ValueError("date must be YYYY-MM-DD")

            if role == "transactions":
                key = row["transaction_id"].strip()
                if key in seen:
                    raise ValueError("duplicate transaction ID")
                seen.add(key)
                if row["status"] not in {"posted", "pending", "disputed"}:
                    raise ValueError("unrecognized transaction status")
                if row["amount_status"] == "confirmed":
                    row["amount"] = number(row["amount"], "confirmed amount")
                elif (row["amount_status"] == "unknown"
                      and row["status"] in {"pending", "disputed"}
                      and not row["amount"].strip()):
                    row["amount"] = ""
                else:
                    raise ValueError("unknown amounts must be blank and pending or disputed")
            elif role == "revenue":
                if row["metric"] not in COUNTS | MONEY_METRICS:
                    raise ValueError("unrecognized revenue metric")
                row["value"] = number(row["value"], "value")
        except ValueError as error:
            raise ValueError(f"{role}, CSV line {line}: {error}") from error
        normalized.append(row)
    return normalized


def synchronize(urls, reporting, prior):
    sources = {}
    metadata = []
    for index, url in enumerate(urls, start=1):
        try:
            role, identity, tab, timestamp, rows = fetch(url)
            if role in sources:
                raise ValueError(f"duplicate source role: {role}")
            records = validate(role, rows)
        except (OSError, ValueError, csv.Error) as error:
            raise ValueError(f"Source URL {index} ({url}): {error}") from error

        versions = ", ".join(sorted({row["source_version"] for row in records}))
        summary = (f"{role} | spreadsheet={identity} | tab={tab} | fetched={timestamp} "
                   f"| versions={versions} | rows={len(rows)}")
        print(summary, flush=True)
        metadata.append(summary)
        sources[role] = records

    report = render_report(sources, metadata, reporting, prior)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as staging:
        for role, rows in sources.items():
            path = Path(staging) / f"{role}.csv"
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=COLUMNS[role])
                writer.writeheader()
                writer.writerows(rows)
        draft = Path(staging) / REPORT.name
        draft.write_text(report, encoding="utf-8")
        REPORT.unlink(missing_ok=True)
        for role in sources:
            name = f"{role}.csv"
            (Path(staging) / name).replace(OUTPUT / name)
        draft.replace(REPORT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", metavar="SHEET_URL", nargs=3)
    parser.add_argument("--reporting-date", required=True, metavar="YYYY-MM-DD")
    parser.add_argument("--prior-business-date", required=True, metavar="YYYY-MM-DD")
    args = parser.parse_args()

    # Serialize runs in this checkout so a failed run cannot remove a concurrent run's files.
    with io.FileIO(__file__, "r") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            reporting = date.fromisoformat(args.reporting_date).isoformat()
            prior = date.fromisoformat(args.prior_business_date).isoformat()
            if (reporting != args.reporting_date or prior != args.prior_business_date
                    or prior >= reporting):
                raise ValueError("use YYYY-MM-DD and a prior business date before the reporting date")
            synchronize(args.urls, reporting, prior)
        except (OSError, ValueError) as error:
            paths = [OUTPUT / f"{role}.csv" for role in COLUMNS]
            paths.append(REPORT)
            failures = []
            for path in paths:
                try:
                    path.unlink(missing_ok=True)
                except OSError as cleanup_error:
                    failures.append(f"{path}: {cleanup_error}")
            parser.exit(1, f"Sync failed: {error}\n" + (
                "Could not invalidate: " + "; ".join(failures) + "\n"
                if failures else "Earlier CSVs and draft invalidated.\n"
            ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
