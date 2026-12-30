import fitz

for name, tamper in (("clean.pdf", False), ("edited.pdf", True)):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Invoice total: 5,000")
    if tamper:
        box = page.search_for("5,000")[0]
        page.draw_rect(box, color=None, fill=(1, 1, 1))   # white patch over the amount
        page.insert_text((box.x0, 72), "9,000")           # type a new amount
    doc.save(name)