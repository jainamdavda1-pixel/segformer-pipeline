"""Create clean and altered sample invoices, run real OCR, and write the results."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from text_forensics import analyze_document

OUT = Path("samples")
BASE = ["INVOICE", "Invoice No: 1042", "Date: 12/11/2026", "Item: Notebook  Qty 10",
        "Total: 500.00", "Thank you", "Total: 500.00"]

CASES = {  # name: (lines, {line index: (dx, dy)}, expected finding type)
    "clean": (BASE, {}, None),
    "changed_total": (BASE[:6] + ["Total: 900.00"], {}, "inconsistent_repeated_value"),
    "shifted_line": (BASE, {3: (14, 0)}, "alignment_anomaly"),
    "changed_single_value": (BASE[:2] + ["Date: 12/01/2026"] + BASE[3:], {}, "none (expected miss)"),
}

OUT.mkdir(exist_ok=True)
rows = ["| Sample | Expected | Found |", "|---|---|---|"]
for name, (lines, shifts, expected) in CASES.items():
    image = Image.new("RGB", (1000, 700), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=32)
    for i, line in enumerate(lines):
        dx, dy = shifts.get(i, (0, 0))
        draw.text((80 + dx, 60 + i * 70 + dy), line, font=font, fill="black")
    path = OUT / f"{name}.png"
    image.save(path)
    result = analyze_document(str(path), document_id=name)
    (OUT / f"{name}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    found = ", ".join(sorted({f["type"] for f in result["findings"]})) or "none"
    if result["status"] != "success":
        found = f"RUN FAILED: {result['errors']}"
    rows.append(f"| {name} | {expected or 'none'} | {found} |")

(OUT / "EVALUATION.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
print("\n".join(rows))
