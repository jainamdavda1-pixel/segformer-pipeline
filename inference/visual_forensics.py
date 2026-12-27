import numpy as np
from preprocessing.preprocessing import preprocess_document_image
from localisation.localisation import localise_suspicious_regions
from visualisation.visualisation import generate_probability_heatmap, generate_heatmap_overlay
from inference.runtime import load_default_predictor


def analyze_document(document_path, predictor=None, threshold=None, min_region_area=10,
                     model_name=None, device=None):
    """Run trained visual-forensics inference. Loads registry default SegFormer-B0 if predictor omitted."""
    if predictor is None:
        predictor = load_default_predictor(model_name=model_name, device=device)

    if threshold is None:
        threshold = getattr(predictor, "threshold", 0.5)
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1.")
    if min_region_area < 1:
        raise ValueError("min_region_area must be at least 1.")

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
    heatmap_result = generate_probability_heatmap(
        probability_map, processed["original_width"], processed["original_height"]
    )
    overlay = generate_heatmap_overlay(processed["original_image"], heatmap_result["heatmap"], alpha=0.45)

    # A lack of predicted pixels is not evidence that a document is genuine.
    assessment = ("suspicious_regions_detected" if localisation["number_of_regions"] > 0
                  else "inconclusive")
    limitations = [
        "Visual predictions alone do not establish document fraud or authenticity.",
        "The selected SegFormer-B0 achieved test global Dice 0.3152 on the combined test set.",
        "The selected model falsely flagged approximately 57.85% of genuine test documents at threshold 0.5 in document-level evaluation.",
        "A no-region result is inconclusive and must not be interpreted as proof of authenticity.",
        "Predictions are limited to the visual evidence represented by the training data."
    ]

    return {
        "status": "success",
        "assessment": assessment,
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
        "outputs": {
            "probability_map": heatmap_result["probability_map"],
            "probability_map_model_size": probability_map,
            "binary_mask": cv2_resize_mask(binary_mask, processed["original_width"], processed["original_height"]),
            "binary_mask_model_size": binary_mask,
            "heatmap": heatmap_result["heatmap"],
            "overlay": overlay
        },
        "limitations": limitations,
        "warnings": ["Research prototype: not validated for production or standalone authenticity decisions."]
    }


def cv2_resize_mask(mask, width, height):
    import cv2
    return cv2.resize(mask, (width, height), interpolation=cv2.INTER_NEAREST)
