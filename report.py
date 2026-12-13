"""Write Excel-compatible reporting sheets with no additional Python packages."""

from dataclasses import dataclass
from pathlib import Path
import csv
import re
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SHEETS = {
    "reconciliation": "Reconciliation",
    "monthly_revenue": "Monthly Revenue",
    "country_revenue": "Markets",
    "cohorts": "Customer Cohorts",
    "rfm_segments": "RFM Segments",
    "line_audit": "Line Audit",
    "validation": "Quality Checks",
}
INTEGER = re.compile(r"-?(0|[1-9][0-9]*)$")
DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)\.[0-9]+$")
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"


@dataclass(frozen=True)
class Metric:
    formula: str
    cached: str
    rate: bool = False


def column_name(position):
    label = ""
    while position:
        position, digit = divmod(position - 1, 26)
        label = chr(ord("A") + digit) + label
    return label


def xml_cell(ref, value, style):
    if isinstance(value, Metric):
        if not (INTEGER.fullmatch(value.cached) or DECIMAL.fullmatch(value.cached)):
            return f'<c r="{ref}" t="str"><f>{escape(value.formula)}</f><v>{escape(value.cached)}</v></c>'
        return f'<c r="{ref}" s="{3 if value.rate else 0}"><f>{escape(value.formula)}</f><v>{escape(value.cached)}</v></c>'
    if not value:
        return f'<c r="{ref}" s="{style}"/>'
    if style != 1 and (INTEGER.fullmatch(value) or DECIMAL.fullmatch(value)):
        return f'<c r="{ref}" s="{style}"><v>{escape(value)}</v></c>'
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'


def sheet_xml(headers, data, styled_headers=None, report=True):
    if styled_headers is None:
        styled_headers = [title.replace("_", " ").title().replace("Sla", "SLA") for title in headers]
    cols = []
    for i, (header, column) in enumerate(zip(styled_headers, zip(*data), strict=True), 1):
        longest = max(len(str(x)) for x in column if not isinstance(x, Metric)) if any(
            not isinstance(x, Metric) for x in column
        ) else 0
        width = min(56 if report else 74, max(14, len(header) + 4, longest + 2))
        cols.append(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>')

    rows = []
    for index, row in enumerate([styled_headers, *data], 1):
        cells = []
        for position, value in enumerate(row, 1):
            if index == 1:
                style = 1
            elif value in {"Alert", "Fail"}:
                style = 4
            elif headers[position - 1].endswith("_rate") and value:
                style = 3
            elif isinstance(value, str) and DECIMAL.fullmatch(value):
                style = 2
            else:
                style = 0
            cells.append(xml_cell(f"{column_name(position)}{index}", value, style))
        row_height = ' ht="26" customHeight="1"' if index == 1 else ""
        rows.append(f'<row r="{index}"{row_height}>{"".join(cells)}</row>')
    last = f"{column_name(len(headers))}{len(data) + 1}"
    filter_xml = f'<autoFilter ref="A1:{last}"/>' if report else ""
    return (
        f'<worksheet xmlns="{NS}"><dimension ref="A1:{last}"/>'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
        'activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="A2" '
        'sqref="A2"/></sheetView></sheetViews><sheetFormatPr defaultRowHeight="17"/>'
        f'<cols>{"".join(cols)}</cols><sheetData>{"".join(rows)}</sheetData>'
        f'{filter_xml}</worksheet>'
    )


def read_report(path):
    with path.open(encoding="utf-8", newline="") as report:
        reader = csv.reader(report)
        return next(reader), list(reader)


STYLES = f"""<styleSheet xmlns="{NS}">
<numFmts count="1"><numFmt numFmtId="164" formatCode="0.0%;-0.0%"/></numFmts>
<fonts count="3">
 <font><sz val="11"/><color rgb="FF172C3D"/><name val="Aptos"/></font>
 <font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Aptos"/></font>
 <font><b/><sz val="11"/><color rgb="FF8C2600"/><name val="Aptos"/></font>
</fonts>
<fills count="4">
 <fill><patternFill patternType="none"/></fill>
 <fill><patternFill patternType="gray125"/></fill>
 <fill><patternFill patternType="solid"><fgColor rgb="FF153950"/><bgColor indexed="64"/></patternFill></fill>
 <fill><patternFill patternType="solid"><fgColor rgb="FFFFE4D4"/><bgColor indexed="64"/></patternFill></fill>
</fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5">
 <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
 <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center"/></xf>
 <xf numFmtId="2" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
 <xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
 <xf numFmtId="0" fontId="2" fillId="3" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""



def overview(reconciliation):
    headers, entries = reconciliation
    record = dict(zip(headers, entries[0], strict=True))
    labels = [
        ("Source transaction lines", "source_rows"),
        ("Gross positive sales (GBP)", "gross_sales_gbp"),
        ("Returns/credit magnitude (GBP)", "returns_gbp"),
        ("Net transaction revenue (GBP)", "net_revenue_gbp"),
        ("Known buyers", "known_buyers"),
        ("Sale orders", "sale_orders"),
        ("Gross sales with no buyer ID (GBP)", "unknown_buyer_sales_gbp"),
        ("Exact duplicate excess lines", "duplicate_excess_rows"),
        ("Net when duplicate rows collapsed (GBP)", "dedup_net_revenue_gbp"),
        ("Last observed day", "last_date"),
    ]
    return ["Metric", "Value"], [
        [label, Metric(f"Reconciliation!{column_name(headers.index(key)+1)}2", record[key], False)]
        for label, key in labels
    ] + [["Scope", "UCI records, 2009–2011; December 2011 is partial."],
         ["Net", "Gross sales minus recorded credit magnitude."],
         ["Retailer", "Historical online retail; no cost or margin data."]]


def write_workbook(exports):
    reports = {label: read_report(exports / (name + ".csv")) for name, label in SHEETS.items()}
    highlights, examples = overview(reports["Reconciliation"])
    worksheets = {"Overview": sheet_xml(highlights, examples, highlights, report=False)}
    for name, (headers, data) in reports.items():
        if name == "Quality Checks":
            data = [[test, "Pass" if passed == "t" else "Fail"] for test, passed in data]
        worksheets[name] = sheet_xml(headers, data)

    workbook_sheets = []
    workbook_relations = []
    types = []
    with ZipFile(exports / "revenue_customer_intelligence.xlsx", mode="w") as workbook:
        def write_part(name, xml):
            # ZipInfo defaults to the ZIP epoch for repeatable sidecar hashes.
            workbook.writestr(ZipInfo(name), xml, compress_type=ZIP_DEFLATED)

        for i, (name, sheet) in enumerate(worksheets.items(), 1):
            path = f"worksheets/sheet{i}.xml"
            workbook_sheets.append(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>')
            workbook_relations.append(f'<Relationship Id="rId{i}" Type="{REL_NS}/worksheet" Target="{path}"/>')
            types.append(f'<Override PartName="/xl/{path}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
            write_part("xl/" + path, sheet)
        workbook_relations.append(f'<Relationship Id="rIdStyles" Type="{REL_NS}/styles" Target="styles.xml"/>')
        write_part("xl/styles.xml", STYLES)
        write_part("xl/workbook.xml",
                          f'<workbook xmlns="{NS}" xmlns:r="{REL_NS}"><bookViews><workbookView/></bookViews>'
                          f'<sheets>{"".join(workbook_sheets)}</sheets><calcPr fullCalcOnLoad="1"/></workbook>')
        write_part("xl/_rels/workbook.xml.rels",
                          f'<Relationships xmlns="{PACKAGE_NS}">{"".join(workbook_relations)}</Relationships>')
        write_part("_rels/.rels",
                          f'<Relationships xmlns="{PACKAGE_NS}"><Relationship Id="rId1" '
                          f'Type="{REL_NS}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        write_part("[Content_Types].xml",
                          f'<Types xmlns="{CONTENT_NS}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                          '<Default Extension="xml" ContentType="application/xml"/>'
                          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                          f'{"".join(types)}</Types>')

def svg_frame(width, height, title, caption, elements):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">'
        f'<title>{escape(title)}</title><desc>{escape(caption)}</desc>'
        f'<rect width="{width}" height="{height}" fill="#f4f7fb"/>'
        f'<g font-family="Arial, sans-serif" fill="#183748"><text x="28" y="37" font-size="25" font-weight="700">{escape(title)}</text>'
        f'<text x="28" y="59" font-size="12">{escape(caption)}</text>{"".join(elements)}</g></svg>\n'
    )


def revenue_chart(exports):
    headers, items = read_report(exports / "monthly_revenue.csv")
    rows = [dict(zip(headers, row, strict=True)) for row in items]
    width, height = 975, 365
    left, right, top, bottom = 85, 945, 94, 297
    gap = (right-left) / len(rows)
    limit = 250000 * (int(max(float(m["gross_sales_gbp"]) for m in rows) / 250000) + 1)

    def y(value):
        return bottom - (bottom - top) * float(value) / limit

    elements = []
    for tick in range(5):
        value = tick * limit / 4
        at = y(value)
        elements.append(f'<line x1="{left}" y1="{at:.1f}" x2="{right}" y2="{at:.1f}" stroke="#d3dce5"/>')
        elements.append(f'<text x="{left-9}" y="{at+4:.1f}" text-anchor="end" font-size="10">£{value / 1000:,.0f}k</text>')
    net_points = []
    for i, row in enumerate(rows):
        pos = left + gap * (i + 0.5)
        bar = y(row["gross_sales_gbp"])
        net = y(row["net_revenue_gbp"])
        color = "#879bb1" if row["partial_month"] == "t" else "#4f7f9f"
        net_points.append(f"{pos:.1f},{net:.1f}")
        elements.append(
            f'<rect x="{pos-gap*.33:.1f}" y="{bar:.1f}" width="{gap*.66:.1f}" height="{bottom-bar:.1f}" fill="{color}">'
            f'<title>{row["month"]}: gross £{float(row["gross_sales_gbp"]):,.2f}; net £{float(row["net_revenue_gbp"]):,.2f}</title></rect>'
        )
        if i % 3 == 0 or i == len(rows)-1:
            elements.append(f'<text x="{pos:.1f}" y="{bottom+18}" text-anchor="middle" font-size="10">{row["month"][:7]}</text>')
    elements.append(f'<polyline points="{" ".join(net_points)}" fill="none" stroke="#af482d" stroke-width="2.5"/>')
    elements.append('<rect x="732" y="72" width="12" height="10" fill="#4f7f9f"/><text x="750" y="81" font-size="11">Gross sales</text>')
    elements.append('<line x1="825" y1="77" x2="840" y2="77" stroke="#af482d" stroke-width="2.5"/><text x="846" y="81" font-size="11">Net revenue</text>')
    elements.append('<text x="85" y="342" font-size="11">Lighter final bar: December 2011 ends on the 9th. Credits are dated when recorded.</text>')
    return svg_frame(width, height, "Monthly revenue and credits", "UCI Online Retail II · transaction values in GBP", elements)


def cohorts_chart(exports):
    headers, items = read_report(exports / "cohorts.csv")
    rows = [dict(zip(headers, row, strict=True)) for row in items]
    cohorts = sorted({row["cohort_month"] for row in rows})
    index = {value: i for i, value in enumerate(cohorts)}
    width, height, left, top, cell_w, cell_h = 975, 690, 95, 110, 32, 19
    elements = []
    for i, cohort in enumerate(cohorts):
        elements.append(f'<text x="82" y="{top+i*cell_h+13}" text-anchor="end" font-size="10">{cohort[:7]}</text>')
    for age in range(len(cohorts)):
        elements.append(f'<text x="{left+age*cell_w+14}" y="{top-8}" text-anchor="middle" font-size="10">{age}</text>')
    for row in rows:
        age, rate = int(row["age_month"]), float(row["retention_rate"])
        x, y = left+age*cell_w, top+index[row["cohort_month"]]*cell_h
        color = tuple(round(a+(b-a)*rate) for a,b in zip((229, 237, 245),(30, 83, 122)))
        ink = "#fff" if rate > 0.6 else "#183748"
        edge = 'stroke="#af482d" stroke-width="1.25"' if row["partial_month"] == "t" else ""
        elements.append(f'<rect x="{x}" y="{y}" width="29" height="17" fill="rgb{color}" {edge}><title>{row["cohort_month"]}, age {age}: {row["active_customers"]} of {row["cohort_size"]} active</title></rect>')
        elements.append(f'<text x="{x+14}" y="{y+12}" text-anchor="middle" font-size="8" fill="{ink}">{rate:.0%}</text>')
    elements.append('<text x="95" y="616" font-size="11">Blank cells are future months outside the observation window. Rust borders mark the partial final month.</text>')
    return svg_frame(width, height, "Repeat purchase by first-order cohort", "Calendar month age · known buyers only · percentage of the original cohort", elements)


def render(exports):
    write_workbook(exports)
    (exports / "monthly_revenue.svg").write_text(revenue_chart(exports), encoding="utf-8")
    (exports / "cohort_retention.svg").write_text(cohorts_chart(exports), encoding="utf-8")

