"""JSON, CSV, and PDF forensic report generation."""

from __future__ import annotations

import csv
import io
import json
from typing import Any
from xml.sax.saxutils import escape


def _flatten(value: Any, prefix: str = "") -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, item in value.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            rows.extend(_flatten(item, next_prefix))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            rows.extend(_flatten(item, f"{prefix}[{index}]"))
    else:
        rows.append((prefix, "" if value is None else str(value)))
    return rows


def _report_json(analysis: dict[str, Any]) -> bytes:
    return json.dumps(analysis, indent=2, ensure_ascii=False, default=str).encode("utf-8")


def _report_csv(analysis: dict[str, Any]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("field", "value"))
    writer.writerows(_flatten(analysis))
    return output.getvalue().encode("utf-8-sig")


def _report_pdf(analysis: dict[str, Any]) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    output = io.BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="MetaLens Forensic Report",
        author="MetaLens",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("MetaLensTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=colors.HexColor("#0f172a"), alignment=TA_LEFT, spaceAfter=5)
    subtitle_style = ParagraphStyle("MetaLensSubtitle", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), spaceAfter=12)
    heading_style = ParagraphStyle("MetaLensHeading", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#0f766e"), spaceBefore=10, spaceAfter=5)
    body_style = ParagraphStyle("MetaLensBody", parent=styles["BodyText"], fontSize=8.5, leading=11)

    file_info = analysis.get("file_info", {}) if isinstance(analysis.get("file_info"), dict) else {}
    hashes = analysis.get("hashes", {}) if isinstance(analysis.get("hashes"), dict) else {}
    gps = analysis.get("gps", {}) if isinstance(analysis.get("gps"), dict) else {}
    forensics = analysis.get("forensics", {}) if isinstance(analysis.get("forensics"), dict) else {}

    story = [
        Paragraph("MetaLens Forensic Report", title_style),
        Paragraph("Image Metadata & Forensics Analyzer", subtitle_style),
        Paragraph("File summary", heading_style),
    ]
    summary_rows = [("Field", "Value")]
    for label, key in (("Filename", "filename"), ("Format", "format"), ("MIME type", "mime_type"), ("Size (bytes)", "size_bytes"), ("Dimensions", "dimensions")):
        summary_rows.append((label, file_info.get(key, "—")))
    summary = Table(summary_rows, colWidths=[42 * mm, 135 * mm], repeatRows=1)
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([summary, Paragraph("Cryptographic hashes", heading_style)])
    hash_rows = [(key.upper(), value) for key, value in hashes.items()]
    hash_table = Table(hash_rows or [("—", "—")], colWidths=[35 * mm, 142 * mm])
    hash_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Courier"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.extend([hash_table, Paragraph("Key findings", heading_style)])
    matched = forensics.get("matched_signatures", [])
    findings = [
        f"Editing or provenance signatures detected: {'Yes' if forensics.get('editing_software_detected') else 'No'}",
        f"AI-related signature detected: {'Yes' if forensics.get('ai_signature_detected') else 'No'}",
        f"Matched signatures: {', '.join(item.get('name', '') for item in matched) or 'None'}",
        f"GPS coordinates: {gps.get('latitude', 'Not found')}, {gps.get('longitude', 'Not found')}",
        f"Reverse-geocoded address: {gps.get('address') or 'Not available'}",
    ]
    for finding in findings:
        story.append(Paragraph(f"• {escape(str(finding))}", body_style))

    metadata = analysis.get("metadata", {})
    if isinstance(metadata, dict):
        story.append(Paragraph("Metadata inventory", heading_style))
        counts = [(str(category), str(len(values) if isinstance(values, dict) else 0)) for category, values in metadata.items()]
        inventory = Table([("Category", "Tags")] + counts, colWidths=[55 * mm, 122 * mm], repeatRows=1)
        inventory.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))
        story.append(inventory)

    document.build(story)
    return output.getvalue()


def generate_report(analysis: dict[str, Any], report_format: str) -> tuple[bytes, str, str]:
    normalized = report_format.lower().strip()
    if normalized == "json":
        return _report_json(analysis), "application/json", "metalens-forensic-report.json"
    if normalized == "csv":
        return _report_csv(analysis), "text/csv; charset=utf-8", "metalens-forensic-report.csv"
    if normalized == "pdf":
        return _report_pdf(analysis), "application/pdf", "metalens-forensic-report.pdf"
    raise ValueError("Report format must be pdf, json, or csv")

