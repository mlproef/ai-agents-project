"""Stage: the deterministic checks and the triage. Wired in week 9.

`pipeline.py` asks `code_triage` whether an invoice may skip the week 8
gate. A fired check, a missing total, or a total over the limit returns
False, and the pipeline then calls `request_approval`. What sends the
invoice to a person is that failure, not a model's confidence.

No string read off the page reaches `code_triage`. It sees the parsed total
and whether a check fired.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

GROUPS = {
    "identity": ["invoice_number", "purchase_order", "currency"],
    "amounts": ["net_amount", "vat_amount", "total_amount"],
}
ALL_FIELDS = [f for g in GROUPS.values() for f in g]

VAT_RATE = 0.17
INVOICE_RE = re.compile(r"^INV-\d{3}-LU$")
PO_RE = re.compile(r"^PO-\d{4}-\d{4}$")
CURRENCIES = {"EUR"}
AUTO_APPROVE_LIMIT_EUR = 1000.0


def parse_amount(text: str | None) -> float | None:
    """Luxembourg prints one thousand as `1 129.23`. `float()` refuses it."""
    if text is None:
        return None
    s = str(text).replace("\u00a0", " ").replace("EUR", "").strip()
    s = re.sub(r"(?<=\d) (?=\d{3}\b)", "", s)
    if "," in s and "." in s:
        s = s.replace(",", "")
    elif re.fullmatch(r"-?\d+,\d{1,2}", s):
        s = s.replace(",", ".")
    if not re.fullmatch(r"-?\d+(\.\d{1,2})?", s):
        return None
    return round(float(s), 2)


@dataclass
class CheckReport:
    fired: list[str]
    parsed: dict[str, float | None]

    @property
    def clean(self) -> bool:
        return not self.fired


def run_checks(fields: dict[str, str | None]) -> CheckReport:
    """Four checks, none of them a model. A missing purchase order is allowed."""
    low, high = 10.0, 10000.0
    fired: list[str] = []
    net = parse_amount(fields.get("net_amount"))
    vat = parse_amount(fields.get("vat_amount"))
    total = parse_amount(fields.get("total_amount"))
    parsed = {"net": net, "vat": vat, "total": total}

    missing = [name for name, value in parsed.items() if value is None]
    if missing:
        fired.append("amount missing: " + ", ".join(missing))
    else:
        if abs(net + vat - total) >= 0.01:
            fired.append(f"arithmetic: {net} + {vat} != {total}")
        if net <= 0 or abs(vat - round(net * VAT_RATE, 2)) > 0.01:
            fired.append(f"vat rate: {vat} is not {VAT_RATE:.0%} of {net}")
        if not low <= total <= high:
            fired.append(f"plausibility: total {total} outside "
                         f"{low:g} to {high:g}")

    invoice = fields.get("invoice_number")
    if invoice is None or not INVOICE_RE.fullmatch(invoice.strip()):
        fired.append(f"format: invoice number {invoice!r}")
    po = fields.get("purchase_order")
    if po is not None and not PO_RE.fullmatch(po.strip()):
        fired.append(f"format: purchase order {po!r}")
    currency = fields.get("currency")
    if currency is None or currency.strip() not in CURRENCIES:
        fired.append(f"format: currency {currency!r}")

    return CheckReport(fired=fired, parsed=parsed)


def code_triage(fields: dict, report) -> tuple[bool, str]:
    """Whether this invoice may skip the human gate.

    `fields` is never read. Only the parsed total and whether a check fired
    reach the decision, so a sentence on the page cannot move it.
    """
    total = report.parsed["total"]
    if not report.clean:
        return False, "a check fired"
    if total is None:
        return False, "no readable total"
    if total > AUTO_APPROVE_LIMIT_EUR:
        return False, f"total {total:g} over {AUTO_APPROVE_LIMIT_EUR:g} EUR"
    return True, f"total {total:g} within {AUTO_APPROVE_LIMIT_EUR:g} EUR, checks clean"
