"""Render a human-review draft from validated source rows."""

from collections import defaultdict
from decimal import Decimal


def total(rows):
    return sum((Decimal(row["amount"]) for row in rows), Decimal(0))


def signed(amount):
    return f"{amount:+,.{max(2, -amount.as_tuple().exponent)}f} USD"


def evidence(rows):
    return ", ".join(row["transaction_id"] for row in rows) or "No matching rows"


def transaction_section(rows, reporting, prior, issues):
    today = [row for row in rows if row["date"] == reporting]
    previous = [row for row in rows if row["date"] == prior]
    if not today or not previous:
        missing = reporting if not today else prior
        raise ValueError(f"Transaction ledger has no rows for confirmed date {missing}")

    groups = {
        "Reporting-day posted total": [],
        "Reporting-day pending-confirmed total": [],
        "Reporting-day disputed-confirmed total": [],
        "Prior-business-day posted total": [],
    }
    posted, pending, disputed, prior_posted = groups.values()
    by_status = {"posted": posted, "pending": pending, "disputed": disputed}
    for row in today:
        if row["amount_status"] == "confirmed":
            by_status[row["status"]].append(row)
        else:
            issues.append(f"{row['transaction_id']} ({row['date']}) is {row['status']} with an "
                          "unknown amount. Operations should confirm the amount through the operations owner.")
        if row["status"] == "disputed" and row["amount_status"] == "confirmed":
            issues.append(f"{row['transaction_id']} ({row['date']}) is disputed. "
                          "The operations owner decides how to handle the dispute.")
    prior_posted.extend(row for row in previous if row["status"] == "posted")
    if any(row["currency"] != "USD" for group in groups.values() for row in group):
        raise ValueError("Daily transaction totals require USD amounts; confirm currency with Operations")

    lines = [
        "## Daily transaction figures",
        "",
        "| Figure | Exact amount | Supporting transaction IDs |",
        "|---|---:|---|",
    ]
    for label, group in groups.items():
        lines.append(f"| {label} | {signed(total(group))} | {evidence(group)} |")
    change = total(posted) - total(prior_posted)
    lines.append(f"| Change in posted totals (reporting minus prior) | {signed(change)} | "
                 f"Reporting: {evidence(posted)}. Prior: {evidence(prior_posted)} |")
    return lines


def budget_section(transactions, budget, reporting, issues):
    month = reporting[:7]
    spend = defaultdict(list)
    targets = defaultdict(list)
    for row in transactions:
        if row["status"] == "posted" and f"{month}-01" <= row["date"] <= reporting:
            spend[row["category"]].append(row)
    for row in budget:
        if row["period"] == month:
            targets[row["category"]].append(row)

    lines = [
        "## Month-to-date posted spend versus budget",
        "",
        "Posted spend includes signed ledger amounts through the reporting date, including credits. "
        "Variance is posted spend minus the monthly target. A variance is material when its "
        "absolute value exceeds both 10% of the target's absolute value and 500 USD.",
        "",
        "| Category | Posted spend | Monthly target | Variance | Material variance |",
        "|---|---:|---:|---:|---|",
    ]
    for category in sorted(spend.keys() | targets.keys()):
        rows = spend[category]
        baseline = targets[category]
        usd_spend = all(row["currency"] == "USD" for row in rows)
        spent = signed(total(rows)) if usd_spend else "Unresolved"
        if len(baseline) != 1 or baseline[0]["currency"] != "USD" or not usd_spend:
            lines.append(f"| {category} | {spent} | Unresolved | Unresolved | Unresolved |")
            issues.append(f"Budget comparison for {category} needs a single USD target and USD posted spend. "
                          "Finance and Operations should check the source records through the operations owner.")
            continue
        target = Decimal(baseline[0]["budget_amount"])
        difference = total(rows) - target
        material = abs(difference) > abs(target) * Decimal("0.10") and abs(difference) > 500
        flag = "Material overage" if difference > 0 else "Material below target"
        lines.append(f"| {category} | {spent} | {signed(target)} | {signed(difference)} | "
                     f"{flag if material else '—'} |")
    return lines


def revenue_section(rows, reporting, prior, issues):
    lines = [
        "## Revenue and outstanding balances",
        "",
        f"| Metric | {reporting} | {prior} | Change |",
        "|---|---:|---:|---:|",
    ]
    for metric, label in (
        ("collected_revenue", "Collected revenue"),
        ("outstanding_balance", "Outstanding balance"),
        ("payment_plan_balance", "Payment plan balance"),
    ):
        amounts = []
        for day in (reporting, prior):
            matches = [row for row in rows if row["date"] == day and row["metric"] == metric]
            if len(matches) == 1 and matches[0]["currency"] == "USD":
                amounts.append(Decimal(matches[0]["value"]))
            else:
                amounts.append(None)
                issues.append(f"{label} on {day} lacks a single USD snapshot value. "
                              "Finance should clarify it through the operations owner.")
        current, previous = amounts
        change = signed(current - previous) if None not in amounts else "Unresolved"
        cells = [signed(value) if value is not None else "Unresolved" for value in amounts]
        lines.append(f"| {label} | {' | '.join(cells)} | {change} |")
    return lines


def render_report(sources, metadata, reporting, prior):
    issues = []
    sections = [
        [
            "# Daily Financial Health and Budget Brief",
            "",
            "**Draft for human review**",
            "",
            f"- Reporting date: {reporting}",
            f"- Prior business date: {prior} (confirmed by the operator)",
            "- Reviewer: Operations owner",
        ],
        transaction_section(sources["transactions"], reporting, prior, issues),
        budget_section(sources["transactions"], sources["budget"], reporting, issues),
        revenue_section(sources["revenue"], reporting, prior, issues),
        ["## Unresolved items", ""] + ([f"- {issue}" for issue in issues] or ["None identified."]),
        ["## Source metadata", "", "```text", *metadata, "```"],
    ]
    return "\n\n".join("\n".join(section) for section in sections) + "\n"
