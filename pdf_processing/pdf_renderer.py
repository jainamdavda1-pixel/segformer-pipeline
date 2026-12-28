"""Safe, sequential PyMuPDF PDF renderer with configurable security and resource limits."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import numpy as np

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz

PDF_MAGIC_HEADER = b"%PDF-"


@dataclass(frozen=True)
class PDFRenderConfig:
    """Security and rendering limits for PDF page rasterisation."""

    dpi: int = 200
    max_dpi: int = 600
    max_file_size_mb: float = 50.0
    max_pages: int = 50
    max_page_width_px: int = 8000
    max_page_height_px: int = 8000
    max_total_pixels: int = 120_000_000
    timeout_seconds: float | None = 60.0

    def __post_init__(self) -> None:
        if self.dpi <= 0 or self.dpi > self.max_dpi:
            raise ValueError(f"dpi must be between 1 and {self.max_dpi}, got {self.dpi}.")
        if self.max_file_size_mb <= 0:
            raise ValueError("max_file_size_mb must be positive.")
        if self.max_pages < 1:
            raise ValueError("max_pages must be at least 1.")
        if self.max_page_width_px < 100 or self.max_page_height_px < 100:
            raise ValueError("Maximum page dimensions must be at least 100 px.")
        if self.max_total_pixels < 10_000:
            raise ValueError("max_total_pixels must be at least 10,000.")
        if self.timeout_seconds is not None and self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive when set.")


@dataclass
class RenderedPDFPage:
    """Single rasterised PDF page in RGB format."""

    page_number: int
    image: np.ndarray
    width_px: int
    height_px: int
    pdf_width_pt: float
    pdf_height_pt: float
    dpi: int


def _check_pdf_magic(pdf_path: Path) -> None:
    with open(pdf_path, "rb") as fh:
        header = fh.read(1024)
    if PDF_MAGIC_HEADER not in header:
        raise ValueError("File does not contain a valid PDF header (%PDF-).")


def validate_pdf(pdf_path: str | Path, config: PDFRenderConfig | None = None) -> dict:
    """Validate PDF existence, size, magic bytes, encryption, and page-count limits."""
    cfg = config or PDFRenderConfig()
    path = Path(pdf_path)

    if not path.is_file():
        raise ValueError(f"PDF file does not exist: {path}")

    file_size = os.path.getsize(path)
    if file_size == 0:
        raise ValueError("PDF file is empty.")

    file_size_mb = file_size / (1024 * 1024)
    if file_size_mb > cfg.max_file_size_mb:
        raise ValueError(
            f"PDF file size ({file_size_mb:.2f} MB) exceeds maximum allowed ({cfg.max_file_size_mb:.2f} MB)."
        )

    _check_pdf_magic(path)

    try:
        doc = fitz.open(str(path), filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Corrupted or unreadable PDF: {exc}") from exc

    try:
        if getattr(doc, "is_encrypted", False) or getattr(doc, "needs_pass", False):
            raise ValueError("Encrypted or password-protected PDFs are not supported.")

        page_count = int(doc.page_count)
        if page_count < 1:
            raise ValueError("PDF contains zero pages.")
        if page_count > cfg.max_pages:
            raise ValueError(
                f"PDF page count ({page_count}) exceeds maximum allowed ({cfg.max_pages})."
            )

        return {
            "valid": True,
            "path": str(path),
            "filename": path.name,
            "file_size_mb": round(file_size_mb, 3),
            "page_count": page_count,
            "dpi": cfg.dpi,
        }
    finally:
        doc.close()


def render_pdf_page(
    doc: "fitz.Document",
    page_index: int,
    config: PDFRenderConfig,
    cumulative_pixels: int = 0,
) -> RenderedPDFPage:
    """Render a single 0-indexed PDF page into an RGB NumPy array with dimension guards."""
    page = doc.load_page(page_index)
    rect = page.rect
    pdf_w_pt = float(rect.width)
    pdf_h_pt = float(rect.height)
    if pdf_w_pt <= 0 or pdf_h_pt <= 0:
        raise ValueError(f"Page {page_index + 1} has non-positive PDF dimensions ({pdf_w_pt}x{pdf_h_pt} pt).")

    zoom = config.dpi / 72.0
    est_w = int(round(pdf_w_pt * zoom))
    est_h = int(round(pdf_h_pt * zoom))

    if est_w > config.max_page_width_px or est_h > config.max_page_height_px:
        raise ValueError(
            f"Page {page_index + 1} rendered dimensions ({est_w}x{est_h} px) exceed "
            f"limit ({config.max_page_width_px}x{config.max_page_height_px} px)."
        )

    est_pixels = est_w * est_h
    if cumulative_pixels + est_pixels > config.max_total_pixels:
        raise ValueError(
            f"Cumulative rendered pixels ({cumulative_pixels + est_pixels}) would exceed "
            f"limit ({config.max_total_pixels})."
        )

    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csRGB, alpha=False)
    try:
        rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3).copy()
        return RenderedPDFPage(
            page_number=page_index + 1,
            image=rgb,
            width_px=int(pix.width),
            height_px=int(pix.height),
            pdf_width_pt=pdf_w_pt,
            pdf_height_pt=pdf_h_pt,
            dpi=config.dpi,
        )
    finally:
        del pix


def iter_rendered_pages(
    pdf_path: str | Path,
    config: PDFRenderConfig | None = None,
) -> Iterator[RenderedPDFPage]:
    """Sequentially render PDF pages one at a time to bound peak memory usage."""
    cfg = config or PDFRenderConfig()
    info = validate_pdf(pdf_path, cfg)
    start_time = time.monotonic()
    cumulative_pixels = 0

    doc = fitz.open(info["path"], filetype="pdf")
    try:
        for page_index in range(info["page_count"]):
            if cfg.timeout_seconds is not None and (time.monotonic() - start_time) > cfg.timeout_seconds:
                raise TimeoutError(
                    f"PDF rendering exceeded timeout of {cfg.timeout_seconds}s at page {page_index + 1}."
                )
            rendered = render_pdf_page(doc, page_index, cfg, cumulative_pixels=cumulative_pixels)
            cumulative_pixels += rendered.width_px * rendered.height_px
            yield rendered
    finally:
        doc.close()
