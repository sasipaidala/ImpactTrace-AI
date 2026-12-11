from io import BytesIO
from textwrap import wrap
from xml.sax.saxutils import escape

from .security.inputs import redact


def report_bytes(title, sections):
    clean = [(redact(heading), [redact(str(item)) for item in content], extra[0] if extra else {})
             for heading, content, *extra in sections]
    title = redact(title)
    try:
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.graphics.shapes import Drawing, Rect, String
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError:
        return simple_pdf(title, clean)
    data = BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#112941")
    styles["Heading2"].textColor = colors.HexColor("#164e63")
    blocks = [Paragraph("ImpactTrace AI", styles["Heading2"]), Paragraph(escape(title), styles["Title"])]
    for name, lines, chart in clean:
        blocks.append(Paragraph(escape(name), styles["Heading2"]))
        if chart and max(chart.values()) > 0:
            drawing = Drawing(390, len(chart) * 17 + 7)
            top = len(chart) * 17
            largest = max(chart.values())
            for index, (label, count) in enumerate(chart.items()):
                y = top - (index + 1) * 17 + 4
                drawing.add(String(3, y + 1, redact(label), fontSize=9))
                drawing.add(Rect(98, y, 218, 8, fillColor=colors.HexColor("#e7edf8"), strokeColor=None))
                drawing.add(Rect(98, y, 218 * count / largest, 8, fillColor=colors.HexColor("#4e83b4"), strokeColor=None))
                drawing.add(String(324, y + 1, str(count), fontSize=9))
            blocks.append(drawing)
        blocks.extend(Paragraph(escape(line), styles["BodyText"]) for line in lines)
        blocks.append(Spacer(1, 8))
    SimpleDocTemplate(data, title=title, author="ImpactTrace AI").build(blocks)
    return data.getvalue()


def simple_pdf(title, sections):
    """Dependency-free PDF used only by the local fallback runtime."""
    text = [("ImpactTrace AI", 21), (title, 16), ("", 10)]
    for name, rows, chart in sections:
        text.append((name, 14))
        for label, count in chart.items():
            text.append((f"{redact(label)}: {count}", 10))
        for row in rows:
            text.extend((line, 10) for line in wrap(row, 91))
        text.append(("", 10))
    pages = [text[i:i + 43] for i in range(0, len(text), 43)]
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    children = []
    for page in pages:
        page_id = len(objects) + 1
        children.append(f"{page_id} 0 R")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F 3 0 R >> >> "
            f"/Contents {page_id + 1} 0 R >>".encode()
        )
        stream = ["0.10 0.20 0.30 rg"]
        y = 785
        for value, font in page:
            value = " ".join(value.split()).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream.append(f"BT /F {font} Tf 48 {y} Td ({value}) Tj ET")
            y -= max(15, font + 4)
        data = "\n".join(stream).encode("latin-1", errors="replace")
        objects.append(f"<< /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(children)}] /Count {len(pages)} >>".encode()
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, content in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + content + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(output)
