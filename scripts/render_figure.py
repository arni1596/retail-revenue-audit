"""Redraw assets/study.svg and assets/detail.svg from outputs/reconciliation.csv.

The script reads the published reconciliation export and writes the figures.
It does not recompute the retail pipeline.
"""

from __future__ import annotations

import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs" / "reconciliation.csv"

PAPER = "#faf4e9"
INK = "#24183b"
PLUM = "#6438a2"
PEACH = "#fbd2b0"
NIGHT = "#17243a"
SERIF = "Georgia, 'Times New Roman', Times, serif"
SANS = "'Segoe UI', Helvetica, Arial, sans-serif"


def money(value: Decimal) -> str:
    quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole, frac = f"{quantized:.2f}".split(".")
    sign = "-" if quantized < 0 else ""
    return f"{sign}£{int(whole):,}.{frac}"


def esc(value: str) -> str:
    return escape(str(value), {"'": "&apos;", '"': "&quot;"})


def text(x, y, value, size, fill, font, weight="400", anchor="start", spacing=None, opacity=None):
    extra = ""
    if spacing is not None:
        extra += f' letter-spacing="{spacing}"'
    if opacity is not None:
        extra += f' fill-opacity="{opacity}"'
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-family="{font}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}"{extra}>{esc(value)}</text>'
    )


def document(width, height, title, desc, parts):
    body = "\n  ".join(parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        f"  <title>{esc(title)}</title>\n"
        f"  <desc>{esc(desc)}</desc>\n"
        f'  <rect width="{width}" height="{height}" fill="{PAPER}"/>\n'
        f"  {body}\n"
        f"</svg>\n"
    )


def load_row():
    with SOURCE.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 1:
        raise SystemExit(f"{SOURCE.name} should contain one reconciliation row, found {len(rows)}")
    row = rows[0]
    net = Decimal(row["net_revenue_gbp"])
    removed = Decimal(row["duplicate_net_gbp"])
    dedup = Decimal(row["dedup_net_revenue_gbp"])
    gross = Decimal(row["gross_sales_gbp"])
    returns = Decimal(row["returns_gbp"])
    if net - removed != dedup:
        raise SystemExit("Exact-match dedup does not equal net minus duplicate_net_gbp")
    if gross - returns != net:
        raise SystemExit("Net transaction value does not equal gross sales minus returns")
    if gross != dedup + removed + returns:
        raise SystemExit("Gross sales do not equal dedup net, duplicate net, and returns")
    millions = (net / Decimal(1_000_000)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if net != Decimal("19445553.14") or millions != Decimal("19.45"):
        raise SystemExit(f"Published net is {net}, which is not £19.45 million")
    if removed != Decimal("431716.87"):
        raise SystemExit(f"Published duplicate net is {removed}, not £431,716.87")
    return {
        "net": net,
        "removed": removed,
        "dedup": dedup,
        "gross": gross,
        "returns": returns,
        "first": row["first_date"],
        "last": row["last_date"],
    }


def segment_widths(values, width):
    total = sum(values, Decimal(0))
    used = Decimal(0)
    widths = []
    for index, value in enumerate(values):
        if index == len(values) - 1:
            piece = width - used
        else:
            piece = (value / total * width).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            used += piece
        widths.append(piece)
    return widths


def stacked_bar(x, y, width, height, amounts):
    widths = segment_widths([amount for _, amount in amounts], Decimal(width))
    parts = []
    cursor = Decimal(x)
    for (color, _), piece in zip(amounts, widths):
        stroke = ' stroke="#6438a2" stroke-width="1.5"' if color == PEACH else ""
        parts.append(
            f'<rect x="{cursor}" y="{y}" width="{piece}" height="{height}" fill="{color}"{stroke}/>'
        )
        cursor += piece
    return parts


def study(facts):
    title = "Net transaction value is £19.45 million"
    desc = (
        "Public UCI Online Retail II. Source lines keep net transaction value of "
        f"{money(facts['net'])}. Exact-match deduplication lowers net by {money(facts['removed'])} "
        f"to {money(facts['dedup'])}."
    )
    parts = [
        text(48, 52, "REVENUE AND CUSTOMER INTELLIGENCE", 16, PLUM, SANS, spacing="1.8"),
        text(1152, 52, "PUBLIC UCI DATA", 16, INK, SANS, anchor="end", opacity="0.72"),
        '<line x1="48" y1="72" x2="1152" y2="72" stroke="#6438a2" stroke-width="1.5"/>',
        text(48, 132, "£19.45 million net", 54, INK, SERIF),
        text(
            48,
            176,
            f"Exact-match deduplication lowers that net by {money(facts['removed'])}. Both treatments are kept.",
            20,
            INK,
            SANS,
        ),
        '<rect x="48" y="214" width="540" height="292" fill="#fbd2b0"/>',
        text(76, 258, "SOURCE LINES KEPT", 16, PLUM, SANS, spacing="1.4"),
        text(76, 322, money(facts["net"]), 40, INK, SERIF),
        text(76, 360, "Net transaction value", 18, INK, SANS),
        '<line x1="76" y1="388" x2="548" y2="388" stroke="#24183b" stroke-opacity="0.18"/>',
        text(76, 428, f"Gross sales  {money(facts['gross'])}", 18, INK, SANS),
        text(76, 464, f"Returns  {money(facts['returns'])}", 18, INK, SANS),
        '<rect x="612" y="214" width="540" height="292" fill="#17243a"/>',
        text(640, 258, "EXACT-MATCH DEDUP", 16, PEACH, SANS, spacing="1.4"),
        text(640, 322, money(facts["dedup"]), 40, PAPER, SERIF),
        text(640, 360, f"Lower by {money(facts['removed'])}", 20, PEACH, SANS),
        '<line x1="640" y1="388" x2="1112" y2="388" stroke="#faf4e9" stroke-opacity="0.28"/>',
        text(640, 428, "Repeated source lines removed", 18, PAPER, SANS),
        text(640, 464, "Source-line net stays on the left", 18, PAPER, SANS, opacity="0.82"),
        *stacked_bar(
            48,
            540,
            1104,
            28,
            [(PLUM, facts["dedup"]), (NIGHT, facts["removed"]), (PEACH, facts["returns"])],
        ),
        '<rect x="48" y="588" width="14" height="14" fill="#6438a2"/>',
        text(72, 601, f"Net kept after dedup  {money(facts['dedup'])}", 16, INK, SANS),
        '<rect x="430" y="588" width="14" height="14" fill="#17243a"/>',
        text(454, 601, f"Removed by dedup  {money(facts['removed'])}", 16, INK, SANS),
        '<rect x="820" y="588" width="14" height="14" fill="#fbd2b0"/>',
        '<rect x="820" y="588" width="14" height="14" fill="none" stroke="#24183b" stroke-opacity="0.35"/>',
        text(844, 601, f"Returns  {money(facts['returns'])}", 16, INK, SANS),
        text(
            48,
            668,
            f"Source outputs/reconciliation.csv · {facts['first']} to {facts['last']} · Public UCI data, not Salesforce",
            16,
            INK,
            SANS,
            opacity="0.72",
        ),
    ]
    return document(1200, 704, title, desc, parts)


def detail(facts):
    title = "Gross sales under both duplicate treatments"
    desc = (
        f"Gross sales of {money(facts['gross'])} split into net kept after exact-match dedup "
        f"{money(facts['dedup'])}, net removed by that dedup {money(facts['removed'])}, "
        f"and returns {money(facts['returns'])}."
    )
    parts = [
        text(48, 52, "REVENUE AND CUSTOMER INTELLIGENCE", 16, PLUM, SANS, spacing="1.8"),
        text(1152, 52, "SAME GROSS SALES", 16, INK, SANS, anchor="end", opacity="0.72"),
        '<line x1="48" y1="72" x2="1152" y2="72" stroke="#6438a2" stroke-width="1.5"/>',
        text(48, 132, money(facts["gross"]), 48, INK, SERIF),
        text(48, 176, "Gross sales, split into the two net treatments and returns.", 20, INK, SANS),
        *stacked_bar(
            48,
            230,
            1104,
            72,
            [(PLUM, facts["dedup"]), (NIGHT, facts["removed"]), (PEACH, facts["returns"])],
        ),
        text(48, 348, "NET KEPT AFTER DEDUP", 16, PLUM, SANS, spacing="1.2"),
        text(48, 392, money(facts["dedup"]), 32, INK, SERIF),
        text(430, 348, "REMOVED BY EXACT DEDUP", 16, PLUM, SANS, spacing="1.2"),
        text(430, 392, money(facts["removed"]), 32, INK, SERIF),
        text(820, 348, "RETURNS", 16, PLUM, SANS, spacing="1.2"),
        text(820, 392, money(facts["returns"]), 32, INK, SERIF),
        '<line x1="48" y1="440" x2="1152" y2="440" stroke="#fbd2b0" stroke-width="3"/>',
        text(
            48,
            488,
            f"Source-line net is {money(facts['dedup'])} + {money(facts['removed'])} = {money(facts['net'])}.",
            20,
            INK,
            SANS,
        ),
        text(
            48,
            528,
            "The dark sliver on the bar is the amount exact-match dedup removes. The pale end is returns.",
            18,
            INK,
            SANS,
            opacity="0.78",
        ),
        text(
            48,
            600,
            f"Source outputs/reconciliation.csv · {facts['first']} to {facts['last']} · Public UCI data, not Salesforce",
            16,
            INK,
            SANS,
            opacity="0.72",
        ),
    ]
    return document(1200, 648, title, desc, parts)


def main():
    facts = load_row()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    (assets / "study.svg").write_text(study(facts), encoding="utf-8")
    (assets / "detail.svg").write_text(detail(facts), encoding="utf-8")
    print(f"net {money(facts['net'])} ({facts['net']})")
    print(f"removed {money(facts['removed'])}")
    print(f"dedup {money(facts['dedup'])}")
    print(f"gross {money(facts['gross'])}")
    print(f"returns {money(facts['returns'])}")
    print(f"source {SOURCE}")


if __name__ == "__main__":
    main()
