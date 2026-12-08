import csv
from decimal import Decimal
from typing import Iterable, Optional

from django.http import StreamingHttpResponse

from config.tenant_context import tenant_scope

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class _EchoBuffer:
    """Minimal write-through buffer so csv.writer yields formatted rows incrementally."""

    def write(self, value: str) -> str:
        return value


def sanitize_csv_cell(value) -> str:
    """Neutralize spreadsheet formula injection while preserving legitimate numeric types."""
    if value is None:
        return ""
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return str(value)

    text = str(value)
    if not text:
        return ""

    stripped = text.lstrip(" \t\r\n")
    if text[0] in _FORMULA_PREFIXES or (stripped and stripped[0] in _FORMULA_PREFIXES):
        return f"'{text}"
    return text


def stream_csv_response(
    filename: str,
    headers: list[str],
    rows: Iterable[Iterable],
    *,
    store_id: Optional[str] = None,
) -> StreamingHttpResponse:
    """Stream UTF-8 BOM CSV incrementally with formula-injection sanitization."""

    def row_stream():
        writer = csv.writer(_EchoBuffer())
        yield "\ufeff" + writer.writerow([sanitize_csv_cell(h) for h in headers])
        if store_id:
            with tenant_scope(store_id):
                for row in rows:
                    yield writer.writerow([sanitize_csv_cell(cell) for cell in row])
        else:
            for row in rows:
                yield writer.writerow([sanitize_csv_cell(cell) for cell in row])

    resp = StreamingHttpResponse(row_stream(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp
