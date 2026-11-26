---
name: daily-financial-health-brief
description: Prepare a read-only, source-traceable draft financial brief for the operations owner.
---

# Daily financial health brief

Run from this skill's directory. Use Python 3.10 or later on macOS or Linux. The script uses the Python standard library, including the Unix file-locking module, and requires HTTPS access to the three Google Sheets via their view-only CSV export.

```sh
python3 scripts/sync_sources.py --reporting-date YYYY-MM-DD --prior-business-date YYYY-MM-DD \
  'TRANSACTION_SHEET_URL' 'BUDGET_SHEET_URL' 'REVENUE_SHEET_URL'
```

Supply the three interview links. Include the sheet tab's `gid` from its browser URL when targeting a specific tab. Confirm both dates before running. The command uses the supplied dates because the academy's business-day calendar is still open. If Python on macOS cannot find its certificate bundle, use the system bundle by prefixing the command with `SSL_CERT_FILE=/etc/ssl/cert.pem` when that file exists.

Each run fetches and validates all three live sources, prints their metadata, and writes three normalized CSVs in `../deliverables/normalized/` and the review draft at `../deliverables/report.md`. If fetching, validation, or draft generation fails, the command identifies the problem and invalidates previous files at those paths. Refer source questions to the operations owner, who can route them to Operations or Finance. The operations owner reviews the draft and approves any follow-up.

See [Business rules](references/business-rules.md) for source ownership, reporting rules, and open date questions.
