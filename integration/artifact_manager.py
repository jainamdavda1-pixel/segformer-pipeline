"""Manage visual-forensics output artifacts separately from evidence JSON metadata."""
from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

SUPPORTED_IMAGE_OUTPUT_FORMATS = {"PNG", "JPEG", "WEBP", "TIFF", "BMP"}


def _sanitize_token(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return cleaned.strip("_") or "document"


class ArtifactManager:
    """Persist visual forensics artifacts to a configurable directory with collision-safe names."""

    def __init__(
        self,
        output_dir: str | Path,
        image_format: str = "PNG",
        save_probability_map: bool = True,
        save_original: bool = True,
    ) -> None:
        self.output_dir = Path(output_dir)
        fmt = image_format.strip().upper()
        if fmt == "JPG":
            fmt = "JPEG"
        if fmt not in SUPPORTED_IMAGE_OUTPUT_FORMATS:
            raise ValueError(
                f"Unsupported artifact image format '{image_format}'. "
                f"Supported: {sorted(SUPPORTED_IMAGE_OUTPUT_FORMATS)}."
            )
        self.image_format = fmt
        self.ext = "jpg" if fmt == "JPEG" else fmt.lower()
        self.save_probability_map = bool(save_probability_map)
        self.save_original = bool(save_original)

    def _save_image(self, array: np.ndarray, path: Path) -> dict[str, Any]:
        Image.fromarray(array).save(path, format=self.image_format)
        return {
            "filename": path.name,
            "relative_path": path.name,
            "path": str(path),
            "format": self.image_format,
            "size_bytes": path.stat().st_size,
        }

    def save_artifacts(
        self,
        outputs: dict[str, Any],
        document_id: str = "document",
        page: int = 1,
        original_image: np.ndarray | None = None,
        unique_suffix: bool = True,
    ) -> dict[str, Any]:
        """Save generated visual outputs and return portable references."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        safe_id = _sanitize_token(document_id)
        if unique_suffix:
            run_tag = uuid.uuid4().hex[:8]
            prefix = f"{safe_id}_page_{int(page):03d}_{run_tag}"
        else:
            prefix = f"{safe_id}_page_{int(page):03d}"

        refs: dict[str, Any] = {}

        if self.save_original and original_image is not None:
            refs["original_document"] = self._save_image(
                original_image.astype(np.uint8),
                self.output_dir / f"{prefix}_original.{self.ext}",
            )

        if self.save_probability_map and "probability_map" in outputs:
            prob_path = self.output_dir / f"{prefix}_probability_map.npy"
            np.save(prob_path, np.asarray(outputs["probability_map"], dtype=np.float32))
            refs["probability_map"] = {
                "filename": prob_path.name,
                "relative_path": prob_path.name,
                "path": str(prob_path),
                "format": "NPY",
                "size_bytes": prob_path.stat().st_size,
            }

        if "binary_mask" in outputs:
            mask_u8 = (np.asarray(outputs["binary_mask"]) > 0).astype(np.uint8) * 255
            refs["binary_mask"] = self._save_image(
                mask_u8,
                self.output_dir / f"{prefix}_binary_mask.{self.ext}",
            )

        if "heatmap" in outputs and outputs["heatmap"] is not None:
            refs["heatmap"] = self._save_image(
                np.asarray(outputs["heatmap"], dtype=np.uint8),
                self.output_dir / f"{prefix}_heatmap.{self.ext}",
            )

        if "overlay" in outputs and outputs["overlay"] is not None:
            refs["overlay"] = self._save_image(
                np.asarray(outputs["overlay"], dtype=np.uint8),
                self.output_dir / f"{prefix}_overlay.{self.ext}",
            )

        return {
            "storage_dir": str(self.output_dir),
            "files": refs,
        }
