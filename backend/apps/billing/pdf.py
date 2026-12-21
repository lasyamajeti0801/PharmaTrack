"""ReportLab PDF invoice generator for PharmaTrack."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import Invoice


def render_invoice_pdf(invoice: Invoice) -> bytes:
    """Render an institutional PharmaTrack Invoice into a styled PDF document."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, title=f"Invoice {invoice.invoice_number}")
    styles = getSampleStyleSheet()
    elements = []

    elements.append(
        Paragraph(
            f"<b>PharmaTrack Enterprise Distribution — Invoice {invoice.invoice_number}</b>",
            styles["Title"],
        )
    )
    elements.append(Spacer(1, 0.15 * inch))

    meta_lines = [
        f"<b>Bill To:</b> {invoice.customer.name} ({invoice.customer.code})",
        f"<b>Pharmacy License:</b> {invoice.customer.pharmacy_license}",
        f"<b>Issue Date:</b> {invoice.issue_date.isoformat()} &nbsp;|&nbsp; "
        f"<b>Due Date:</b> {invoice.due_date.isoformat()}",
        f"<b>Status:</b> {invoice.status.upper()} &nbsp;|&nbsp; "
        f"<b>Currency:</b> {invoice.currency}",
    ]
    for line in meta_lines:
        elements.append(Paragraph(line, styles["Normal"]))
    elements.append(Spacer(1, 0.2 * inch))

    table_data = [["SKU", "Description", "Qty", "Unit Price", "Line Total"]]
    for item in invoice.items.select_related("medicine").all():
        table_data.append(
            [
                item.medicine.sku,
                item.description,
                str(item.quantity),
                f"${item.unit_price:.2f}",
                f"${item.line_total:.2f}",
            ]
        )

    items_table = Table(
        table_data,
        colWidths=[1.1 * inch, 2.9 * inch, 0.6 * inch, 1.0 * inch, 1.0 * inch],
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2744")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 0.2 * inch))

    totals_data = [
        ["Subtotal", f"${invoice.subtotal_amount:.2f}"],
        ["Discount", f"-${invoice.discount_amount:.2f}"],
        ["Tax", f"${invoice.tax_amount:.2f}"],
        ["Total", f"${invoice.total_amount:.2f}"],
        ["Amount Paid", f"${invoice.amount_paid:.2f}"],
        ["Balance Due", f"${invoice.balance_due:.2f}"],
    ]
    totals_table = Table(totals_data, colWidths=[4.8 * inch, 1.8 * inch])
    totals_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
                ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
                ("LINEABOVE", (0, 3), (-1, 3), 1, colors.HexColor("#0F2744")),
            ]
        )
    )
    elements.append(totals_table)

    doc.build(elements)
    return buffer.getvalue()
