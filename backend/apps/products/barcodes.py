"""Barcode (Code128 SVG) and QR code (PNG) generation utilities."""

from __future__ import annotations

import io
import json

import barcode
import qrcode
from barcode.writer import SVGWriter


def build_default_barcode_value(sku: str) -> str:
    """Derive a deterministic Code128-safe barcode identifier from SKU."""
    cleaned = "".join(ch for ch in sku.upper() if ch.isalnum() or ch == "-")
    return f"PT-{cleaned}"[:64]


def generate_code128_svg(code_value: str) -> bytes:
    """Render a Code128 barcode as SVG bytes."""
    code128_cls = barcode.get_barcode_class("code128")
    buffer = io.BytesIO()
    code128_cls(code_value, writer=SVGWriter()).write(buffer)
    return buffer.getvalue()


def generate_medicine_qr_png(medicine_id: str, sku: str, barcode_value: str) -> bytes:
    """Render a medicine traceability QR payload as PNG bytes."""
    payload = json.dumps(
        {
            "type": "pharmatrack_medicine",
            "id": str(medicine_id),
            "sku": sku,
            "barcode": barcode_value,
        },
        separators=(",", ":"),
    )
    img = qrcode.make(payload)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def parse_scanned_code(raw_code: str) -> dict[str, str]:
    """Extract lookup identifiers from either plain barcode/SKU text or QR JSON payload."""
    trimmed = raw_code.strip()
    if trimmed.startswith("{"):
        try:
            parsed = json.loads(trimmed)
            if isinstance(parsed, dict):
                return {
                    "id": str(parsed.get("id", "")).strip(),
                    "sku": str(parsed.get("sku", "")).strip(),
                    "barcode": str(parsed.get("barcode", "")).strip(),
                }
        except json.JSONDecodeError:
            pass
    return {"code": trimmed}
