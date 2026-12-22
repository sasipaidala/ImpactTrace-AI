import re

from app.reports import report_bytes


def test_report_preserves_redacted_text_metadata_and_vector_chart():
    pdf = report_bytes("Café (review)", [
        ("Change impact", [r"Open (review) \ notes", "api_key=hidden-report-value", "source → target"],
         {"Direct": 4, "Indirect": 2, "Unchanged": 0}),
        ("Unresolved", [], {"Warnings": 0}),
    ])
    text = [bytes.fromhex(chunk.decode()).decode("cp1252")
            for chunk in re.findall(rb"<([0-9a-f]+)> Tj", pdf)]
    title = re.search(rb"/Title <([0-9a-f]+)>", pdf).group(1)
    assert bytes.fromhex(title.decode()).decode("utf-16") == "Café (review)"
    assert text == ["ImpactTrace AI", "Café (review)", "Change impact",
                    "Direct", "4", "Indirect", "2", "Unchanged", "0", r"Open (review) \ notes",
                    "api_key=[REDACTED]", "source -> target", "Unresolved"]
    assert re.findall(rb"0\.31 0\.51 0\.71 rg 204 \d+ ([\d.]+) 8 re f", pdf) == [b"218.00", b"109.00", b"0.00"]
    assert b"/Subtype /Image" not in pdf


def test_report_paginates_long_evidence_and_keeps_pdf_offsets_valid():
    long_path = "source/" + "a" * 240 + ".py:1"
    pdf = report_bytes("Architecture", [("Evidence", [f"Record {n:03}" for n in range(100)] + [long_path])])
    assert len(re.findall(rb"/Type /Page\b", pdf)) >= 3
    streams = re.findall(rb"<< /Length (\d+) >>\nstream\n(.*?)\nendstream", pdf, flags=re.S)
    assert len(streams) == len(re.findall(rb"/Type /Page\b", pdf))
    lines = []
    for size, stream in streams:
        assert int(size) == len(stream)
        for line in stream.splitlines():
            y, text = re.search(rb" (\d+) Tm <([0-9a-f]+)> Tj", line).groups()
            assert 48 <= int(y) < 794
            lines.append(bytes.fromhex(text.decode()).decode("cp1252"))
    assert [line for line in lines if line.startswith("Record")] == [f"Record {n:03}" for n in range(100)]
    assert "".join(lines[lines.index("Record 099") + 1:]) == long_path
    xref = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
    entries = pdf[xref:].splitlines()
    assert entries[0] == b"xref"
    total = int(entries[1].split()[1])
    for number, entry in enumerate(entries[3:total + 2], 1):
        offset = int(entry.split()[0])
        assert pdf[offset:].startswith(f"{number} 0 obj\n".encode())
