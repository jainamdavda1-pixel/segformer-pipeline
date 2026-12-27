"""Run an actual SegFormer checkpoint smoke test and save visual evidence."""
from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from visual_forensics import analyze
INPUT = ROOT / "sample_inputs" / "sample_document.png"
OUTPUT = ROOT / "sample_outputs" / "trained_segformer_smoke_test"
OUTPUT.mkdir(parents=True, exist_ok=True)

result = analyze(str(INPUT))

Image.fromarray(result["outputs"]["binary_mask"].astype(np.uint8) * 255).save(OUTPUT / "binary_mask.png")
Image.fromarray(result["outputs"]["heatmap"].astype(np.uint8)).save(OUTPUT / "probability_heatmap.png")
Image.fromarray(result["outputs"]["overlay"].astype(np.uint8)).save(OUTPUT / "overlay.png")
np.save(OUTPUT / "probability_map.npy", result["outputs"]["probability_map"].astype(np.float32))

metadata = {
    "status": result["status"],
    "assessment": result["assessment"],
    "model": result["model"],
    "model_version": result["model_version"],
    "model_is_real": result["model_is_real"],
    "threshold": result["threshold"],
    "document": result["document"],
    "number_of_regions": result["localisation"]["number_of_regions"],
    "limitations": result["limitations"],
    "warnings": result["warnings"]
}
(OUTPUT / "metadata.json").write_text(json.dumps(metadata, indent=2))
print(json.dumps(metadata, indent=2))
print(f"Saved actual-checkpoint outputs to: {OUTPUT}")
