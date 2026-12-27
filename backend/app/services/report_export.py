"""Render a report as PDF, Excel or CSV."""
import csv
import io
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.drawing.image import Image as SheetImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

BLUE, LINE, ICE, INK, GREY = (colors.HexColor(x) for x in ("#365FB0", "#C3CDDC", "#EDF4FC", "#101D3B", "#55617A"))
LOGO = Path(__file__).resolve().parents[1] / "assets" / "more-logo.png"
NUMERIC = ("money", "percent", "number", "integer")


def show(v, kind: str) -> str:
    if v is None or v == "":
        return "Not available" if kind in NUMERIC else "-"
    if kind == "money":
        return f"-${abs(v):,.0f}" if v < 0 else f"${v:,.0f}"
    if kind == "percent":
        return f"{v:.1f}%"
    if kind == "integer":
        return f"{v:,.0f}"
    if kind == "number":
        return f"{v:,.1f}"
    if isinstance(v, date):
        return f"{v:%d %b %Y}"
    return str(v)


def safe_cell(v):
    """Stop spreadsheet programs from running text that starts like a formula."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def to_csv(r: dict) -> bytes:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow([r["title"]])
    w.writerow(["Scope", safe_cell(r["scope"])])
    w.writerow(["Period", r["from"], r["to"]])
    w.writerow(["Data", r["data_note"]])
    for s in r["sections"]:
        w.writerow([])
        w.writerow([safe_cell(s["title"])])
        if s["text"]:
            w.writerow([safe_cell(s["text"])])
        for x in s["metrics"]:
            w.writerow([safe_cell(x["label"]), "" if x["value"] is None else safe_cell(x["value"])])
        if s["table"]:
            w.writerow([c["label"] for c in s["table"]["columns"]])
            for row in s["table"]["rows"]:
                w.writerow(["" if v is None else safe_cell(v) for v in row])
    return out.getvalue().encode("utf-8-sig")


FORMATS = {"money": '"$"#,##0;[Red]-"$"#,##0', "percent": '0.0"%"', "number": "#,##0.0", "integer": "#,##0", "date": "dd mmm yyyy"}


def to_xlsx(r: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    logo = SheetImage(LOGO)
    logo.width, logo.height = 86, 64  # The logo's own proportions, 432 by 321.
    ws.add_image(logo, "C1")
    ws["A1"], ws["A1"].font = r["title"], Font(size=16, bold=True, color="365FB0")
    for i, (a, b) in enumerate([("Scope", r["scope"]), ("From", r["from"]), ("To", r["to"]), ("Prepared by", r["prepared_by"]), ("Data", r["data_note"])], 2):
        ws.cell(i, 1, a).font = Font(bold=True)
        cell = ws.cell(i, 2, safe_cell(b))
        cell.alignment = Alignment(horizontal="left")
        if isinstance(b, date):
            cell.number_format = FORMATS["date"]
    row = 8
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 44, 44
    used = {"summary"}
    for s in r["sections"]:
        if s["text"] or s["metrics"]:
            ws.cell(row, 1, s["title"]).font = Font(bold=True, color="365FB0", size=12)
            row += 1
            if s["text"]:
                c = ws.cell(row, 1, safe_cell(s["text"]))
                ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
                c.alignment = Alignment(wrap_text=True, vertical="top")
                ws.row_dimensions[row].height = 15 * (len(s["text"]) // 85 + 1)
                row += 1
            for x in s["metrics"]:
                ws.cell(row, 1, x["label"])
                c = ws.cell(row, 2, "Not available" if x["value"] is None else safe_cell(x["value"]))
                c.number_format, c.alignment = FORMATS.get(x["type"], "General"), Alignment(horizontal="left")
                row += 1
            row += 1
        if s["table"]:
            name = base = "".join(ch for ch in s["title"] if ch not in "[]:*?/\\")[:28]
            n = 2
            while name.lower() in used:
                name, n = f"{base[:25]} {n}", n + 1
            used.add(name.lower())
            sheet = wb.create_sheet(name)
            for j, c in enumerate(s["table"]["columns"], 1):
                cell = sheet.cell(1, j, c["label"])
                cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="365FB0")
                cell.alignment = Alignment(horizontal="right" if c["type"] in NUMERIC else "left", vertical="center")
                longest = max([len(c["label"]), *(len(show(v[j - 1], c["type"])) for v in s["table"]["rows"])])
                sheet.column_dimensions[get_column_letter(j)].width = min(max(longest + 3, 10), 60)
            for i, values in enumerate(s["table"]["rows"], 2):
                for j, (v, c) in enumerate(zip(values, s["table"]["columns"], strict=True), 1):
                    cell = sheet.cell(i, j, safe_cell(v))
                    cell.number_format = FORMATS.get(c["type"], "General")
                    if c["type"] == "text":
                        cell.alignment = Alignment(wrap_text=True, vertical="top")
            sheet.freeze_panes = "A2"
            if s["table"]["rows"]:
                sheet.auto_filter.ref = sheet.dimensions
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def to_pdf(r: dict) -> bytes:
    out = io.BytesIO()
    widest = max([len(s["table"]["columns"]) for s in r["sections"] if s["table"]] or [0])
    page = landscape(A4) if widest > 5 else A4
    doc = SimpleDocTemplate(out, pagesize=page, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=23 * mm, bottomMargin=16 * mm, title=r["title"], author="MORE360")
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=INK)
    cell = ParagraphStyle("cell", parent=body, fontSize=8, leading=10.5)
    right = ParagraphStyle("right", parent=cell, alignment=TA_RIGHT)
    head = ParagraphStyle("head", parent=cell, fontName="Helvetica-Bold", textColor=BLUE)
    head_right = ParagraphStyle("head_right", parent=head, alignment=TA_RIGHT)
    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=20, leading=25, textColor=BLUE)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=16, textColor=BLUE, spaceBefore=12, spaceAfter=5, keepWithNext=1)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, textColor=GREY)
    P = lambda t, st: Paragraph(escape(t), st)  # noqa: E731
    flow = [P(r["title"], h1), P(f"{r['scope']}  |  {r['from']:%d %b %Y} to {r['to']:%d %b %Y}  |  Prepared by {r['prepared_by']} on {r['prepared_on']:%d %b %Y}", small), P(r["data_note"], small), Spacer(1, 6)]
    for s in r["sections"]:
        flow.append(P(s["title"], h2))
        if s["text"]:
            flow += [P(s["text"], body), Spacer(1, 4)]
        if s["metrics"]:
            t = Table([[P(x["label"], cell), P(show(x["value"], x["type"]), right)] for x in s["metrics"]], colWidths=[80 * mm, 45 * mm], hAlign="LEFT")
            t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("LEFTPADDING", (0, 0), (0, -1), 0)]))
            flow += [t, Spacer(1, 6)]
        if s["table"] and s["table"]["rows"]:
            cols = s["table"]["columns"]
            # Width follows content, within limits, so long text wraps and numbers stay on one line.
            need = []
            for j, c in enumerate(cols):
                longest = max([len(c["label"]) + 1, *(len(show(row[j], c["type"])) for row in s["table"]["rows"])])
                need.append(max(longest, 7) * 1.6 if longest <= 14 else min(longest, 46))
            widths = [doc.width * n / sum(need) for n in need]
            data = [[P(c["label"], head_right if c["type"] in NUMERIC else head) for c in cols]] + [[P(show(v, c["type"]), right if c["type"] in NUMERIC else cell) for v, c in zip(row, cols, strict=True)] for row in s["table"]["rows"]]
            t = Table(data, colWidths=widths, repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), ICE), ("LINEBELOW", (0, 0), (-1, 0), 0.8, BLUE), ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
            flow.append(t)

    def furniture(canvas, d):
        top = page[1] - 15 * mm
        left = 16 * mm + 6  # Lines up with the text, which the page frame insets by 6 points.
        canvas.drawImage(str(LOGO), left, top, height=6.5 * mm, width=6.5 * mm * 432 / 321, mask="auto")
        x = left + 11 * mm
        canvas.setFont("Helvetica-Bold", 11)
        canvas.setFillColor(INK)
        canvas.drawString(x, top + 1.6 * mm, "MORE")
        canvas.setFillColor(BLUE)
        canvas.drawString(x + canvas.stringWidth("MORE", "Helvetica-Bold", 11), top + 1.6 * mm, "360")
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GREY)
        canvas.drawString(16 * mm, 9 * mm, f"MORE360  |  {r['data_note']}")
        canvas.drawRightString(page[0] - 16 * mm, 9 * mm, f"Page {d.page}")

    doc.build(flow, onFirstPage=furniture, onLaterPages=furniture)
    return out.getvalue()
