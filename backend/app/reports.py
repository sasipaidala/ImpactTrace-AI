from textwrap import wrap

from .security.inputs import redact


PAGE_WIDTH, PAGE_HEIGHT, MARGIN = 595, 842, 48
TEXT_WIDTH = PAGE_WIDTH - 2 * MARGIN
BODY_COLOR = "0.10 0.20 0.30"
HEADING_COLOR = "0.09 0.31 0.39"


class ReportPages:
    """Lay out redacted text and horizontal vector bars within printable margins."""

    def __init__(self):
        self.pages = [[]]
        self.y = PAGE_HEIGHT - MARGIN

    def reserve(self, height):
        if self.y - height < MARGIN:
            self.pages.append([])
            self.y = PAGE_HEIGHT - MARGIN

    def text(self, value, x, y, size, font, color):
        # Hex string operands keep report contents out of the PDF instruction grammar.
        encoded = value.encode("cp1252", errors="replace").hex()
        self.pages[-1].append(f"{color} rg BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm <{encoded}> Tj ET")

    def paragraph(self, value, *, size=10, heading=False):
        value = " ".join(value.replace("→", "->").split())
        # Courier has a fixed 0.6-em advance. Use a conservative bound for Helvetica Bold.
        columns = int(TEXT_WIDTH / (size * (1.1 if heading else 0.6)))
        leading = size + 5
        lines = wrap(value, columns, break_on_hyphens=False)
        if heading:
            self.reserve(leading * len(lines) + 17)
        for line in lines:
            self.reserve(leading)
            self.text(line, MARGIN, self.y - size, size,
                      "Heading" if heading else "Body", HEADING_COLOR if heading else BODY_COLOR)
            self.y -= leading

    def chart(self, values):
        largest = max(values.values(), default=0)
        if largest <= 0:
            return
        for label, count in values.items():
            labels = wrap(" ".join(redact(str(label)).split()), 26) or [""]
            height = max(17, len(labels) * 12 + 4)
            self.reserve(height)
            y = self.y - 13
            for index, line in enumerate(labels):
                self.text(line, MARGIN, y - index * 12, 9, "Body", BODY_COLOR)
            self.pages[-1].append(f"0.91 0.93 0.97 rg 204 {y - 1} 218 8 re f")
            self.pages[-1].append(f"0.31 0.51 0.71 rg 204 {y - 1} {218 * count / largest:.2f} 8 re f")
            self.text(str(count), 432, y, 9, "Body", BODY_COLOR)
            self.y -= height


def report_bytes(title, sections):
    title = redact(title)
    layout = ReportPages()
    layout.paragraph("ImpactTrace AI", size=13, heading=True)
    layout.paragraph(title, size=21, heading=True)
    layout.y -= 8
    for name, rows, *extra in sections:
        layout.paragraph(redact(name), size=14, heading=True)
        if extra:
            layout.chart(extra[0])
        for row in rows:
            layout.paragraph(redact(str(row)))
        layout.y -= 8

    metadata_title = (b"\xfe\xff" + title.encode("utf-16be", errors="replace")).hex()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        f"<< /Title <{metadata_title}> /Author (ImpactTrace AI) >>".encode("ascii"),
    ]
    children = []
    for page in layout.pages:
        page_id = len(objects) + 1
        children.append(f"{page_id} 0 R")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
            f"/Resources << /Font << /Body 3 0 R /Heading 4 0 R >> >> "
            f"/Contents {page_id + 1} 0 R >>".encode()
        )
        data = "\n".join(page).encode("ascii")
        objects.append(f"<< /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(children)}] /Count {len(children)} >>".encode()
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, content in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + content + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R /Info 5 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(output)
