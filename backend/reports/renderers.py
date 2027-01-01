"""CSV / PDF renderers for report data (Feature 22).

CSV uses the stdlib `csv` module; PDF uses ReportLab platypus. No external
services are touched - everything is generated locally and returned as bytes.
Every file starts with the mandated header block: report name, generated_at,
farmer username and the period label.
"""
import csv
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)


def _header_rows(report, generated_at, farmer_username, period, owner_label="Farmer"):
    return [
        ["Report", report.name],
        ["Generated At", generated_at.strftime("%Y-%m-%d %H:%M:%S")],
        [owner_label, farmer_username],
        ["Period", period],
    ]


def render_csv(report, generated_at, farmer_username, period, owner_label="Farmer"):
    """Return CSV text for a ReportData plus its header and summary blocks."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    for row in _header_rows(report, generated_at, farmer_username, period, owner_label):
        writer.writerow(row)
    writer.writerow([])
    writer.writerow(report.columns)
    for row in report.rows:
        writer.writerow(row)
    if report.summary:
        writer.writerow([])
        writer.writerow(["Summary"])
        for label, value in report.summary:
            writer.writerow([label, value])
    return buf.getvalue()


def render_pdf(report, generated_at, farmer_username, period, owner_label="Farmer"):
    """Return PDF bytes for a ReportData plus header and summary blocks."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4),
                            leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm)
    styles = getSampleStyleSheet()
    title_style = styles["Heading2"]
    meta_style = styles["Normal"]
    cell_style = styles["BodyText"]
    cell_style.fontSize = 8
    cell_style.leading = 10

    elements = [Paragraph(report.name, title_style), Spacer(1, 4)]
    for label, value in _header_rows(report, generated_at, farmer_username, period, owner_label):
        elements.append(Paragraph(f"<b>{label}:</b> {value}", meta_style))
    elements.append(Spacer(1, 10))

    header = [Paragraph(f"<b>{c}</b>", cell_style) for c in report.columns]
    table_data = [header]
    for row in report.rows:
        table_data.append([Paragraph(str(c), cell_style) for c in row])

    num_cols = max(1, len(report.columns))
    avail = landscape(A4)[0] - 24 * mm
    col_w = [avail / num_cols] * num_cols
    table = Table(table_data, colWidths=col_w, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2e7d32")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f8e9")]),
    ]))
    elements.append(table)

    if report.summary:
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("<b>Summary</b>", meta_style))
        summary_data = [[Paragraph(str(k), cell_style), Paragraph(str(v), cell_style)]
                        for k, v in report.summary]
        st = Table(summary_data, colWidths=[avail * 0.4, avail * 0.4])
        st.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.append(st)

    if not report.rows:
        elements.append(Spacer(1, 6))
        elements.append(Paragraph("No records for this period.", meta_style))

    doc.build(elements)
    return buf.getvalue()
