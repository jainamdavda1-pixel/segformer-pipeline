"""Run an actual SegFormer checkpoint smoke test on a supplied or temporary document image."""
from pathlib import Path
import json
import sys
import tempfile
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from visual_forensics import analyze


def main():
    if len(sys.argv) > 1:
        result = analyze(sys.argv[1])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            doc_path = Path(tmp) / "smoke_test.png"
            Image.fromarray(np.full((600, 500, 3), 240, dtype=np.uint8)).save(doc_path)
            result = analyze(str(doc_path))

    metadata = {
        "status": result["status"],
        "assessment": result["assessment"],
        "model": result["model"],
        "model_version": result["model_version"],
        "model_is_real": result["model_is_real"],
        "device": result.get("device"),
        "threshold": result["threshold"],
        "document": result["document"],
        "number_of_regions": result["localisation"]["number_of_regions"],
        "limitations": result["limitations"],
        "warnings": result["warnings"],
    }
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
