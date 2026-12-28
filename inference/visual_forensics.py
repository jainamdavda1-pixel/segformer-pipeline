from pathlib import Path
import numpy as np
from preprocessing.preprocessing import preprocess_document_image
from localisation.localisation import localise_suspicious_regions
from visualisation.visualisation import generate_probability_heatmap, generate_heatmap_overlay
from inference.runtime import load_default_predictor
from integration.artifact_manager import ArtifactManager
from integration.evidence_adapter import to_evidence_response


def _build_limitations(predictor):
    arch = str(getattr(predictor, "architecture", "")).lower()
    name = str(getattr(predictor, "model_name", "")).lower()
    base = [
        "Visual predictions alone do not establish document fraud or authenticity.",
        "Region-level probabilities are uncalibrated model scores, not calibrated probabilities of forgery.",
        "A no-region result is inconclusive and must not be interpreted as proof of authenticity.",
        "Predictions are limited to the visual evidence represented by the training data.",
    ]
    if arch == "segformer" or "segformer" in name:
        base.insert(
            1,
            "SegFormer-B0 achieved test global Dice 0.31515 (IoU 0.18705, Precision 0.37963, Recall 0.26939) "
            "on the combined test set and falsely flagged 57.85% (1,153/1,993) of genuine test documents "
            "at threshold 0.5 in document-level evaluation (58.71% in original aggregate).",
        )
    elif arch == "unet" or "unet" in name:
        base.insert(
            1,
            "U-Net-ResNet34 achieved test global Dice 0.27097 and genuine-document FPR 90.37% "
            "at threshold 0.5 on the combined test set (comparison baseline only).",
        )
    return base


def analyze_document(document_path, predictor=None, threshold=None, min_region_area=10,
                     model_name=None, device=None, document_id=None, page=1,
                     output_dir=None, generate_artifacts=True, artifact_format="PNG",
                     include_evidence=False, session_id=None):
    """Run trained visual-forensics inference. Loads registry default SegFormer-B0 if predictor omitted."""
    if predictor is None:
        predictor = load_default_predictor(model_name=model_name, device=device)

    if threshold is None:
        threshold = getattr(predictor, "threshold", 0.5)
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1.")
    if min_region_area < 1:
        raise ValueError("min_region_area must be at least 1.")
    if page < 1:
        raise ValueError("page must be at least 1.")

    processed = preprocess_document_image(str(document_path))
    probability_map = np.asarray(predictor(processed["model_input"]), dtype=np.float32)
    if probability_map.shape != (512, 512):
        raise ValueError(f"Predictor must return a 512x512 map, got {probability_map.shape}.")
    if not np.isfinite(probability_map).all() or probability_map.min() < 0 or probability_map.max() > 1:
        raise ValueError("Prediction must contain finite probabilities in [0, 1].")

    binary_mask = (probability_map >= threshold).astype(np.uint8)
    localisation = localise_suspicious_regions(
        binary_mask,
        original_width=processed["original_width"],
        original_height=processed["original_height"],
        min_area=min_region_area,
        probability_map=probability_map
    )

    orig_prob_map = cv2_resize_prob(probability_map, processed["original_width"], processed["original_height"])
    orig_binary_mask = cv2_resize_mask(binary_mask, processed["original_width"], processed["original_height"])

    if generate_artifacts:
        heatmap_result = generate_probability_heatmap(
            probability_map, processed["original_width"], processed["original_height"]
        )
        heatmap = heatmap_result["heatmap"]
        overlay = generate_heatmap_overlay(processed["original_image"], heatmap, alpha=0.45)
    else:
        heatmap = None
        overlay = None

    # A lack of predicted pixels is not evidence that a document is genuine.
    assessment = ("suspicious_regions_detected" if localisation["number_of_regions"] > 0
                  else "inconclusive")
    limitations = _build_limitations(predictor)
    resolved_doc_id = document_id or Path(processed["validation"]["filename"]).stem

    outputs = {
        "probability_map": orig_prob_map,
        "probability_map_model_size": probability_map,
        "binary_mask": orig_binary_mask,
        "binary_mask_model_size": binary_mask,
        "heatmap": heatmap,
        "overlay": overlay,
    }

    result = {
        "status": "success",
        "assessment": assessment,
        "document_id": resolved_doc_id,
        "page": int(page),
        "model": getattr(predictor, "model_name", "custom_predictor"),
        "model_version": getattr(predictor, "model_version", "unversioned"),
        "model_is_real": bool(getattr(predictor, "is_trained_model", False)),
        "device": str(getattr(predictor, "device", "unknown")),
        "threshold": float(threshold),
        "document": {
            "filename": processed["validation"]["filename"],
            "width": processed["original_width"],
            "height": processed["original_height"],
            "format": processed["validation"]["format"]
        },
        "localisation": localisation,
        "outputs": outputs,
        "limitations": limitations,
        "warnings": ["Research prototype: not validated for production or standalone authenticity decisions."]
    }

    if output_dir is not None and generate_artifacts:
        manager = ArtifactManager(output_dir=output_dir, image_format=artifact_format)
        result["artifacts"] = manager.save_artifacts(
            outputs=outputs,
            document_id=resolved_doc_id,
            page=page,
            original_image=processed["original_image"],
        )

    if include_evidence:
        result["evidence"] = to_evidence_response(
            result,
            document_id=resolved_doc_id,
            page=page,
            artifacts=result.get("artifacts"),
            session_id=session_id,
        )

    return result


def cv2_resize_prob(prob_map, width, height):
    import cv2
    return cv2.resize(prob_map.astype(np.float32), (width, height), interpolation=cv2.INTER_LINEAR)


def cv2_resize_mask(mask, width, height):
    import cv2
    return cv2.resize(mask, (width, height), interpolation=cv2.INTER_NEAREST)
