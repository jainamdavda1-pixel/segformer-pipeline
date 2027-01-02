"""DocuTrust - Member 3: Metadata and Structural Forensics module.

Single entry point:
    analyse_document(file_path, document_id) -> dict   (shared evidence JSON v0.1.0)

Findings are indicators, never proof. Every finding names its source and limitations.
Coordinates: bbox in pixels at 300 DPI, origin top-left of the original page.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import signal
import statistics
import threading
from contextlib import contextmanager

MODULE_NAME = "metadata_forensics"
MODULE_VERSION = "0.1.0"

# ---- safety limits (agree with Member 5) -------------------------------------
MAX_FILE_MB = 50
MAX_PAGES = 300
TIMEOUT_S = 60
DPI = 300
PT2PX = DPI / 72.0

# Tools that edit existing PDFs/images (lower-case substrings of producer/creator/software)
EDITOR_TOOLS = [
    "ilovepdf", "smallpdf", "4-heights", "pdf-tools.com", "sejda", "pdfescape", "pdf24",
    "canva", "photoshop", "gimp", "foxit phantom", "nitro", "pdfelement", "wondershare",
    "pdffiller", "dochub", "pdf candy", "soda pdf",
    "adobe acrobat pro", "acrobat pro", "photopea", "snapseed", "picsart", "lightroom",
]

# Rule catalogue: id -> (type, category, severity, confidence, limitation)
RULES = {
    "mod_before_creation": ("metadata", "medium", 0.6,
        "Clock errors or tools that rewrite dates can also cause this."),
    "mod_date_much_later": ("metadata", "low", 0.3,
        "Legitimate re-saving, printing or compression also updates the modification date."),
    "editor_producer": ("metadata", "medium", 0.5,
        "Editing tools are also used for harmless tasks such as compressing, merging or rotating."),
    "metadata_missing": ("metadata", "info", 0.2,
        "Many tools, messaging apps and privacy settings strip metadata legitimately."),
    "exif_editing_software": ("metadata", "medium", 0.5,
        "Phones and apps re-save images for harmless reasons such as cropping or filters."),
    "exif_modified_after_original": ("metadata", "low", 0.35,
        "Any re-save (rotation, filters, sharing apps) can update DateTime."),
    "extension_content_mismatch": ("metadata", "medium", 0.5,
        "Can come from careless renaming; it is also a security concern in its own right."),
    "page_size_inconsistency": ("structure", "low", 0.35,
        "Merged documents and mixed A4/Letter sources legitimately mix page sizes."),
    "font_outlier": ("structure", "low", 0.35,
        "Stamps, signatures, form fill-ins and headings can legitimately use a rare font."),
    "covered_text": ("structure", "high", 0.75,
        "Redaction and form templates also draw filled shapes over text."),
    "overlapping_text": ("structure", "medium", 0.55,
        "Bold effects, form fields and some generators overprint text intentionally."),
    "image_over_text": ("structure", "medium", 0.5,
        "Logos, stamps and signatures placed over text are common in genuine documents."),
    "annotation_over_text": ("structure", "medium", 0.5,
        "Reviewers' comments and highlights are annotations too."),
    "incremental_update": ("structure", "low", 0.3,
        "Signing, form filling and annotations also append incremental updates."),
    "text_added_to_image_page": ("structure", "medium", 0.55,
        "OCR tools and some print drivers add small text layers to image pages."),
    "no_text_layer": ("structure", "info", 0.1,
        "Normal for scanned or photographed documents; not a tampering sign."),
    "active_content": ("structure", "medium", 0.4,
        "Some genuine forms contain JavaScript; it is mainly a security concern."),
    "signature_status": ("signature", "info", 0.0,
        "Signature checks prove integrity only for the signed revision and depend on certificate trust."),
}
PREFIX = {"metadata": "META", "structure": "STR", "signature": "SIG"}


class _Timeout(Exception):
    pass


@contextmanager
def _time_limit(seconds):
    if not hasattr(signal, "SIGALRM") or threading.current_thread() is not threading.main_thread():
        yield; return
    def handler(signum, frame):
        raise _Timeout()
    old = signal.signal(signal.SIGALRM, handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def _sniff(path):
    with open(path, "rb") as f:
        head = f.read(16)
    if head.startswith(b"%PDF"):
        return "pdf"
    if b"%PDF" in head:
        return "pdf"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG"):
        return "png"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "webp"
    return "unknown"


def _parse_pdf_date(s):
    if not s:
        return None
    m = re.match(r"D?:?(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?([Zz+\-])?(\d{2})?'?(\d{2})?", s)
    if not m:
        return None
    y, mo, d, h, mi, se, sign, oh, om = m.groups()
    try:
        base = dt.datetime(int(y), int(mo or 1), int(d or 1), int(h or 0), int(mi or 0), int(se or 0))
    except ValueError:
        return None
    off = dt.timedelta(0)
    if sign in ("+", "-") and oh:
        off = dt.timedelta(hours=int(oh), minutes=int(om or 0))
        if sign == "-":
            off = -off
    return (base - off).replace(tzinfo=dt.timezone.utc)


def _px(rect):
    return [round(rect[0] * PT2PX), round(rect[1] * PT2PX), round(rect[2] * PT2PX), round(rect[3] * PT2PX)]


def _family(fontname):
    n = fontname.split("+", 1)[-1]
    n = re.sub(r"-Identity-[HV]$", "", n)
    n = re.split(r"[-,]", n)[0]
    n = re.sub(r"(MT|PS|PSMT|Std|Pro)$", "", n)
    n = re.sub(r"(Bold|Italic|Oblique|Regular|Light|Medium|Semibold|Black)+$", "", n, flags=re.I)
    low = n.lower()
    for k, v in {"helv": "helvetica", "arial": "arial", "times": "times", "tiro": "times",
                 "cour": "courier"}.items():
        if low.startswith(k):
            return v
    return low or fontname.lower()


def _overlap_frac(a, b):
    """Fraction of rect a covered by rect b. Rects are (x0,y0,x1,y1)."""
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    return ix * iy / area


def _is_whiteish(color):
    # near-pure white only; light table shading / tinted cards are not "cover" patches
    return color is not None and len(color) >= 3 and min(color[:3]) >= 0.97


class _Report:
    def __init__(self, document_id):
        self.doc = document_id
        self.findings = []
        self.errors = []
        self.counts = {"metadata": 0, "structure": 0, "signature": 0}

    def add(self, rule, description, page=None, bbox=None, source="", severity=None,
            confidence=None, extra=None):
        cat, sev, conf, lim = RULES[rule]
        self.counts[cat] += 1
        f = {
            "evidence_id": f"{PREFIX[cat]}-{self.counts[cat]:03d}",
            "type": rule,
            "category": cat,
            "description": description,
            "page": page,
            "bbox": bbox,
            "severity": severity or sev,
            "confidence": confidence if confidence is not None else conf,
            "source": source,
            "limitations": lim,
        }
        if extra:
            f["details"] = extra
        self.findings.append(f)


# ------------------------------------------------------------------ PDF
def _pdf_metadata(doc, rep, details):
    m = {k: v for k, v in (doc.metadata or {}).items() if v}
    xmp = doc.get_xml_metadata() or ""
    xmp_tools = sorted(set(re.findall(r"(?:CreatorTool|Producer|softwareAgent)[^>]*>([^<]+)<", xmp)))
    details["metadata"] = {"info": m, "xmp_present": bool(xmp.strip()), "xmp_tools": xmp_tools}
    src = "pymupdf_metadata_rules"

    meaningful = {k: v for k, v in m.items() if k not in ("format", "encryption")}
    if not meaningful and not xmp.strip():
        rep.add("metadata_missing", "The PDF has no document information or XMP metadata.", source=src)
        return

    c = _parse_pdf_date(m.get("creationDate"))
    md = _parse_pdf_date(m.get("modDate"))
    if c and md:
        if md < c - dt.timedelta(minutes=1):
            rep.add("mod_before_creation",
                    f"Modification date ({md:%Y-%m-%d %H:%M} UTC) is earlier than creation date ({c:%Y-%m-%d %H:%M} UTC).",
                    source=src)
        elif md - c > dt.timedelta(days=1):
            gap = (md - c).days
            rep.add("mod_date_much_later",
                    f"Document was modified {gap} days after it was created.", source=src,
                    extra={"gap_days": gap})

    producer = m.get("producer", "")
    creator = m.get("creator", "")
    tools = " | ".join([producer, creator] + xmp_tools).lower()
    hit = next((t for t in EDITOR_TOOLS if t in tools), None)
    if hit:
        rep.add("editor_producer",
                f"Metadata names a PDF/image editing tool (creator: '{creator or '-'}', producer: '{producer or '-'}').",
                source=src, extra={"matched_tool": hit})


def _pdf_structure(doc, raw, rep, details):
    import fitz  # noqa
    pages = []
    fam_chars = {}
    spans_all = []
    for pno in range(len(doc)):
        p = doc[pno]
        info = {"page": pno + 1, "size_pt": [round(p.rect.width, 1), round(p.rect.height, 1)],
                "rotation": p.rotation}
        try:
            trace = p.get_texttrace()
        except Exception:
            trace = []
        spans = []
        for t in trace:
            text = "".join(chr(c[0]) for c in t.get("chars", []) if c[0] > 31).strip()
            if not text:
                continue
            fam = _family(t.get("font", ""))
            spans.append({"page": pno + 1, "seq": t.get("seqno", 0), "bbox": tuple(t["bbox"]),
                          "font": t.get("font", ""), "family": fam, "text": text,
                          "opacity": t.get("opacity", 1), "type": t.get("type", 0)})
            fam_chars[fam] = fam_chars.get(fam, 0) + len(text)
        spans_all.extend(spans)
        info["text_chars"] = sum(len(s["text"]) for s in spans)
        imgs = []
        try:
            for im in p.get_image_info():
                imgs.append(tuple(im["bbox"]))
        except Exception:
            pass
        info["images"] = len(imgs)
        try:
            drawings = p.get_drawings()
        except Exception:
            drawings = []
        info["drawings"] = len(drawings)
        annots = list(p.annots() or [])
        info["annotations"] = [a.type[1] for a in annots]
        info["fonts"] = sorted({f[3] for f in p.get_fonts()})
        pages.append(info)

        try:
            log_all = p.get_bboxlog()
        except Exception:
            log_all = []
        # cover-and-retype: small opaque white patch drawn over existing content,
        # with new text drawn right on top of it
        page_area = p.rect.width * p.rect.height
        patches = [d for d in drawings
                   if d.get("fill") is not None and _is_whiteish(d.get("fill"))
                   and (d.get("fill_opacity") or 1) >= 0.9
                   and (d["rect"].width * d["rect"].height) < 0.05 * page_area]
        for d in patches:
            dr = tuple(d["rect"])
            # (a) letters of earlier text hidden under the patch
            hidden = 0
            for t in trace:
                if t.get("seqno", 0) >= d["seqno"]:
                    continue
                for ch in t.get("chars", []):
                    if ch[0] <= 32:
                        continue
                    cb = ch[3]
                    cx, cy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
                    if dr[0] <= cx <= dr[2] and dr[1] <= cy <= dr[3]:
                        hidden += 1
            # (b) earlier non-text content hidden under the patch:
            #     small vector shapes (e.g. glyphs drawn as paths) mostly inside it,
            #     or the patch sitting on top of an earlier image (scan / photo)
            hidden_shapes = 0
            for e in drawings:
                if e.get("seqno", 0) >= d["seqno"]:
                    continue
                er = tuple(e["rect"])
                ea = max(1e-6, (er[2] - er[0]) * (er[3] - er[1]))
                if ea >= (dr[2] - dr[0]) * (dr[3] - dr[1]):
                    continue                      # background boxes bigger than the patch
                col = e.get("fill") or e.get("color")
                if col is not None and _is_whiteish(col):
                    continue
                if _overlap_frac(er, dr) >= 0.6:
                    hidden_shapes += 1
            on_image = any(_overlap_frac(dr, tuple(r)) >= 0.9 and k < d["seqno"]
                           for k, (typ, r) in enumerate(log_all) if typ == "fill-image")
            # (c) new text placed on the patch straight after it
            retyped = [x for x in spans if 0 < x["seq"] - d["seqno"] <= 3
                       and _overlap_frac(x["bbox"], dr) >= 0.5]
            if hidden >= 2:
                rep.add("covered_text",
                        f"{hidden} characters of existing text are hidden under an opaque white shape drawn after them"
                        + (" and new text was typed on top" if retyped else "") + ".",
                        page=pno + 1, bbox=_px(dr), source="pymupdf_drawing_order",
                        extra={"hidden_chars": hidden, "retyped": bool(retyped)})
            elif retyped and (hidden_shapes >= 2 or on_image):
                what = f"{hidden_shapes} earlier vector shapes" if hidden_shapes >= 2 else "part of an underlying image"
                rep.add("covered_text",
                        f"An opaque white patch hides {what} and new text was typed on top (cover-and-retype pattern).",
                        page=pno + 1, bbox=_px(dr), source="pymupdf_drawing_order",
                        extra={"hidden_chars": 0, "hidden_shapes": hidden_shapes, "on_image": on_image, "retyped": True})

        # overlapping text spans (two different texts on the same spot)
        for i in range(len(spans)):
            for j in range(i + 1, len(spans)):
                a, b = spans[i], spans[j]
                if a["text"] == b["text"]:
                    continue
                if _overlap_frac(a["bbox"], b["bbox"]) > 0.5 and _overlap_frac(b["bbox"], a["bbox"]) > 0.3:
                    r = (min(a["bbox"][0], b["bbox"][0]), min(a["bbox"][1], b["bbox"][1]),
                         max(a["bbox"][2], b["bbox"][2]), max(a["bbox"][3], b["bbox"][3]))
                    rep.add("overlapping_text", "Two different text runs occupy the same position.",
                            page=pno + 1, bbox=_px(r), source="pymupdf_text_layout")

        # image placed over text (image drawn after text)
        try:
            log = p.get_bboxlog()
        except Exception:
            log = []
        text_boxes = [(k, r) for k, (typ, r) in enumerate(log) if "text" in typ and typ != "ignore-text"]
        # transparency per image (stamps/seals/logos are usually transparent PNGs)
        alpha_boxes = []
        try:
            smask = {x[0]: x[1] for x in p.get_images(full=True)}
            for im in p.get_image_info(xrefs=True):
                if smask.get(im.get("xref"), 0) > 0 or im.get("has-mask"):
                    alpha_boxes.append(tuple(im["bbox"]))
        except Exception:
            pass
        for k, (typ, r) in enumerate(log):
            if typ != "fill-image":
                continue
            page_area = p.rect.width * p.rect.height
            if (r[2] - r[0]) * (r[3] - r[1]) > 0.6 * page_area:
                continue  # full-page background / scan
            if any(tk < k and _overlap_frac(tr, r) >= 0.6 for tk, tr in text_boxes):
                transparent = any(_overlap_frac(tuple(r), a) > 0.9 and _overlap_frac(a, tuple(r)) > 0.9 for a in alpha_boxes)
                if transparent:
                    rep.add("image_over_text",
                            "A transparent image (stamp, seal or logo-like) is drawn over existing text.",
                            page=pno + 1, bbox=_px(r), source="pymupdf_draw_order", severity="low", confidence=0.25)
                else:
                    rep.add("image_over_text", "An opaque image is drawn on top of existing text, hiding it.",
                            page=pno + 1, bbox=_px(r), source="pymupdf_draw_order")

        # annotations that cover text
        for a in annots:
            if a.type[1] in ("FreeText", "Square", "Stamp", "Ink", "Redact"):
                if any(_overlap_frac(s["bbox"], tuple(a.rect)) >= 0.5 for s in spans):
                    reviewer = a.type[1] in ("Stamp", "Ink")
                    rep.add("annotation_over_text",
                            f"A {a.type[1]} annotation sits on top of page text"
                            + (" (reviewer-style mark)." if reviewer else ", which can hide or replace it."),
                            page=pno + 1, bbox=_px(a.rect), source="pymupdf_annotations",
                            severity="low" if reviewer else None, confidence=0.25 if reviewer else None)

        # text layer
        page_area = p.rect.width * p.rect.height
        img_cover = sum((r[2] - r[0]) * (r[3] - r[1]) for r in imgs) / page_area if imgs else 0
        if info["text_chars"] == 0 and (imgs or drawings):
            rep.add("no_text_layer", "Page has no text layer (image or vector only), typical of scans.",
                    page=pno + 1, source="pymupdf_text_layout")
        elif 0 < info["text_chars"] <= 40 and (img_cover > 0.3 or len(drawings) > 200):
            r = spans[0]["bbox"]
            for s in spans[1:]:
                r = (min(r[0], s["bbox"][0]), min(r[1], s["bbox"][1]), max(r[2], s["bbox"][2]), max(r[3], s["bbox"][3]))
            rep.add("text_added_to_image_page",
                    f"An otherwise image/vector page carries only {info['text_chars']} characters of real text.",
                    page=pno + 1, bbox=_px(r), source="pymupdf_text_layout",
                    extra={"text_chars": info["text_chars"]})

    # page sizes
    sizes = {}
    for pg in pages:
        key = tuple(sorted(round(v) for v in pg["size_pt"]))
        sizes.setdefault(key, []).append(pg["page"])
    if len(sizes) > 1:
        rep.add("page_size_inconsistency",
                "Pages have different sizes: " + "; ".join(f"{a}x{b} pt on pages {v}" for (a, b), v in sizes.items()),
                source="pymupdf_structure")

    # font outlier: a font family with a tiny share of the text
    total = sum(fam_chars.values())
    if total >= 80 and len(fam_chars) >= 2:
        for fam, n in fam_chars.items():
            if n / total < 0.08:
                hits = [s for s in spans_all if s["family"] == fam]
                # escalate if the rare font sits where text was covered
                covered = [f for f in rep.findings if f["type"] == "covered_text"]
                sev, conf = "low", 0.35
                for s in hits:
                    for c in covered:
                        if c["page"] == s["page"] and _overlap_frac(_px(s["bbox"]), c["bbox"]) > 0.3:
                            sev, conf = "medium", 0.6
                bb = hits[0]["bbox"]
                rep.add("font_outlier",
                        f"Font '{hits[0]['font'].split('+')[-1]}' is used for only {n} of {total} characters "
                        f"({100*n/total:.1f}%), unlike the rest of the document.",
                        page=hits[0]["page"], bbox=_px(bb), source="pymupdf_fonts",
                        severity=sev, confidence=conf,
                        extra={"spans": len(hits), "family": fam})

    # incremental updates
    n_eof = raw.count(b"%%EOF")
    if n_eof > 1:
        rep.add("incremental_update",
                f"File contains {n_eof} revisions (incremental updates appended after the original save).",
                source="raw_byte_scan", extra={"revisions": n_eof})

    # active content / embedded files
    active = [k for k in (b"/JavaScript", b"/JS ", b"/Launch", b"/EmbeddedFile", b"/RichMedia") if k in raw]
    if active:
        rep.add("active_content", "PDF contains active or embedded content: " +
                ", ".join(a.decode().strip() for a in active) + " (not executed).",
                source="raw_byte_scan")

    details["structure"] = {"page_count": len(doc), "pages": pages,
                            "font_families_chars": fam_chars, "revisions": n_eof}


def _pdf_signatures(path, rep, details):
    out = {"status": "not_present", "signatures": []}
    try:
        import logging
        logging.getLogger("pyhanko").setLevel(logging.CRITICAL)
        logging.getLogger("pyhanko_certvalidator").setLevel(logging.CRITICAL)
        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import async_validate_pdf_signature
        import asyncio
        from concurrent.futures import ThreadPoolExecutor

        def validate_pdf_signature(sig):
            # pyHanko is async inside; asyncio.run() fails when an event loop is already
            # running (Jupyter, Colab, FastAPI). Run it on a fresh loop in a worker thread then.
            def run():
                return asyncio.run(async_validate_pdf_signature(sig))
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                return run()
            with ThreadPoolExecutor(max_workers=1) as ex:
                return ex.submit(run).result()
    except Exception as e:
        out["status"] = "unable_to_verify"
        out["note"] = f"pyHanko not available: {type(e).__name__}"
        details["signature"] = out
        rep.add("signature_status", "Signature check could not run (library unavailable).",
                source="pyhanko_signature_check", confidence=0.0)
        return
    try:
        with open(path, "rb") as f:
            r = PdfFileReader(f, strict=False)
            sigs = r.embedded_signatures
            if not sigs:
                details["signature"] = out
                return
            worst = "valid"
            for s in sigs:
                try:
                    st = validate_pdf_signature(s)
                    mods = str(st.modification_level).split(".")[-1]
                    cov = str(st.coverage).split(".")[-1]
                    rec = {"field": s.field_name, "intact": st.intact, "crypto_valid": st.valid,
                           "trusted": st.trusted, "coverage": cov, "modification_level": mods,
                           "signer": str(s.signer_cert.subject.human_friendly) if s.signer_cert else None}
                    if not st.intact or not st.valid:
                        rec["status"] = "invalid"
                    else:
                        rec["status"] = "valid"
                    out["signatures"].append(rec)
                    if rec["status"] == "invalid":
                        worst = "invalid"
                        rep.add("signature_status",
                                f"Signature '{s.field_name}' is INVALID: the signed bytes no longer match (document changed).",
                                source="pyhanko_signature_check", severity="high", confidence=0.9, extra=rec)
                    else:
                        changed = cov != "ENTIRE_FILE" or mods not in ("NONE",)
                        sev, conf = ("info", 0.9)
                        desc = f"Signature '{s.field_name}' is cryptographically valid"
                        desc += "" if st.trusted else " but the certificate is NOT trusted (e.g. self-signed)"
                        if changed:
                            sev, conf = "high", 0.8
                            desc += f"; the file was changed AFTER signing (modification level {mods})."
                            worst = "invalid" if worst != "invalid" else worst
                        else:
                            desc += "; no changes after signing."
                        rep.add("signature_status", desc, source="pyhanko_signature_check",
                                severity=sev, confidence=conf, extra=rec)
                except Exception as e:
                    out["signatures"].append({"field": s.field_name, "status": "unable_to_verify",
                                              "error": type(e).__name__})
                    worst = "unable_to_verify" if worst == "valid" else worst
                    rep.add("signature_status", f"Signature '{s.field_name}' could not be verified ({type(e).__name__}).",
                            source="pyhanko_signature_check", confidence=0.0)
            out["status"] = worst
    except Exception as e:
        out["status"] = "unable_to_verify"
        out["note"] = type(e).__name__
        rep.add("signature_status", "Signature structure could not be read (malformed file?).",
                source="pyhanko_signature_check", confidence=0.0)
    details["signature"] = out


# ------------------------------------------------------------------ images
def _image_metadata(path, kind, rep, details):
    from PIL import Image, ExifTags
    src = "pillow_exif_rules"
    with Image.open(path) as im:
        im.verify()
    with Image.open(path) as im:
        exif = im.getexif()
        tags = {ExifTags.TAGS.get(k, str(k)): v for k, v in exif.items()}
        try:
            sub = exif.get_ifd(0x8769)
            tags.update({ExifTags.TAGS.get(k, str(k)): v for k, v in sub.items()})
        except Exception:
            pass
        size = im.size
        info_keys = [k for k in im.info.keys() if k not in ("dpi", "jfif", "jfif_version", "jfif_unit", "jfif_density")]
    clean = {k: (v.decode(errors="ignore") if isinstance(v, bytes) else v) for k, v in tags.items()
             if k in ("Make", "Model", "Software", "DateTime", "DateTimeOriginal", "DateTimeDigitized",
                      "Artist", "ImageDescription")}
    details["metadata"] = {"format": kind, "size_px": list(size), "exif": {k: str(v) for k, v in clean.items()},
                           "other_keys": info_keys}
    details["structure"] = {"page_count": 1, "pages": [{"page": 1, "size_px": list(size)}]}
    details["signature"] = {"status": "not_present", "note": "Images carry no PDF signatures."}
    if not clean:
        rep.add("metadata_missing", "The image has no EXIF metadata (camera, software or dates).", source=src)
        return
    sw = str(clean.get("Software", "")).lower()
    hit = next((t for t in EDITOR_TOOLS if t in sw), None)
    if hit:
        rep.add("exif_editing_software", f"EXIF Software field names an editor: '{clean.get('Software')}'.",
                source=src, extra={"matched_tool": hit})
    def p(s):
        try:
            return dt.datetime.strptime(str(s).strip(), "%Y:%m:%d %H:%M:%S")
        except Exception:
            return None
    o, m = p(clean.get("DateTimeOriginal")), p(clean.get("DateTime"))
    if o and m and m - o > dt.timedelta(hours=1):
        rep.add("exif_modified_after_original",
                f"Image was re-saved {(m - o).days} days after it was taken (DateTime vs DateTimeOriginal).",
                source=src)


# ------------------------------------------------------------------ entry point
def analyse_document(file_path, document_id):
    rep = _Report(document_id)
    details = {}
    status = "success"
    out_doc = lambda st: {
        "module": MODULE_NAME, "status": st, "document_id": document_id,
        "module_version": MODULE_VERSION, "findings": rep.findings, "errors": rep.errors,
        "details": details,
    }
    try:
        size_mb = os.path.getsize(file_path) / 1e6
    except OSError as e:
        rep.errors.append({"stage": "open", "error": type(e).__name__})
        return out_doc("failed")
    if size_mb > MAX_FILE_MB:
        rep.errors.append({"stage": "limits", "error": f"file larger than {MAX_FILE_MB} MB"})
        return out_doc("unsupported")

    kind = _sniff(file_path)
    ext = os.path.splitext(file_path)[1].lower().lstrip(".")
    ext_kind = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "pdf": "pdf", "tif": "tiff",
                "tiff": "tiff", "webp": "webp"}.get(ext, "unknown")
    details["file"] = {"extension": ext, "detected_type": kind, "size_mb": round(size_mb, 3)}
    if kind != "unknown" and ext_kind != "unknown" and kind != ext_kind:
        rep.add("extension_content_mismatch",
                f"File extension says '{ext}' but the content is {kind.upper()}.",
                source="magic_byte_check")
    if kind == "unknown":
        rep.errors.append({"stage": "type", "error": "unsupported or unrecognised file type"})
        return out_doc("unsupported")

    try:
        with _time_limit(TIMEOUT_S):
            if kind == "pdf":
                import fitz
                fitz.TOOLS.mupdf_display_errors(False)
                raw = open(file_path, "rb").read()
                try:
                    doc = fitz.open(stream=raw, filetype="pdf")
                except Exception as e:
                    rep.errors.append({"stage": "parse", "error": f"PDF could not be opened ({type(e).__name__})"})
                    return out_doc("failed")
                if doc.is_repaired or b"%%EOF" not in raw[-1024:]:
                    rep.errors.append({"stage": "parse", "error": "PDF is damaged or truncated; results may be incomplete"})
                    status = "partial"
                if len(doc) > MAX_PAGES:
                    rep.errors.append({"stage": "limits", "error": f"more than {MAX_PAGES} pages"})
                    return out_doc("unsupported")
                if doc.needs_pass:
                    rep.errors.append({"stage": "parse", "error": "PDF is password protected"})
                    return out_doc("unsupported")
                for stage, fn in (("metadata", lambda: _pdf_metadata(doc, rep, details)),
                                  ("structure", lambda: _pdf_structure(doc, raw, rep, details))):
                    try:
                        fn()
                    except _Timeout:
                        raise
                    except Exception as e:
                        rep.errors.append({"stage": stage, "error": type(e).__name__})
                        status = "partial"
                if status == "partial" and any(e["stage"] == "parse" for e in rep.errors):
                    details["signature"] = {"status": "unable_to_verify", "note": "damaged file"}
                    rep.add("signature_status", "Signature not checked because the file is damaged.",
                            source="pyhanko_signature_check", confidence=0.0)
                else:
                    _pdf_signatures(file_path, rep, details)
                doc.close()
            else:
                try:
                    _image_metadata(file_path, kind, rep, details)
                except _Timeout:
                    raise
                except Exception as e:
                    rep.errors.append({"stage": "image", "error": type(e).__name__})
                    status = "partial"
    except _Timeout:
        rep.errors.append({"stage": "limits", "error": f"analysis exceeded {TIMEOUT_S}s"})
        status = "partial"
    except Exception as e:  # never crash the pipeline
        rep.errors.append({"stage": "unexpected", "error": type(e).__name__})
        status = "failed"
    return out_doc(status)


if __name__ == "__main__":
    import json, sys
    print(json.dumps(analyse_document(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "doc"), indent=2, default=str))
