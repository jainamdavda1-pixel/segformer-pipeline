import cv2
import numpy as np


def localise_suspicious_regions(
    binary_mask,
    original_width=None,
    original_height=None,
    min_area=10,
    probability_map=None
):
    """
    Extract connected suspicious regions from a binary mask.

    binary_mask:
        2D array containing 0 (normal) and 1 or 255 (suspicious).

    min_area:
        Minimum connected-component area in mask pixels.
    """

    if binary_mask is None:
        raise ValueError("Binary mask cannot be empty.")

    if binary_mask.ndim != 2:
        raise ValueError("Expected a 2D binary mask.")

    if binary_mask.size == 0:
        raise ValueError("Binary mask has no pixels.")

    if min_area < 1:
        raise ValueError("min_area must be at least 1.")

    mask = (binary_mask > 0).astype(np.uint8)

    mask_height, mask_width = mask.shape

    if probability_map is not None:
        prob_map = np.asarray(probability_map, dtype=np.float32)
        if prob_map.shape != mask.shape:
            raise ValueError(
                f"probability_map shape {prob_map.shape} does not match binary_mask shape {mask.shape}."
            )
    else:
        prob_map = None

    if original_width is None:
        original_width = mask_width

    if original_height is None:
        original_height = mask_height

    if original_width <= 0 or original_height <= 0:
        raise ValueError("Original dimensions must be positive.")

    total_pixels = mask_height * mask_width

    # Identify connected foreground components
    num_labels, labels, stats, centroids = (
        cv2.connectedComponentsWithStats(
            mask,
            connectivity=8
        )
    )

    regions = []

    for label_id in range(1, num_labels):

        x, y, width, height, area = stats[label_id]

        # Ignore very small regions if requested
        if area < min_area:
            continue

        center_x, center_y = centroids[label_id]

        # Map coordinates back to original image dimensions (clamped to [0, width] x [0, height])
        scale_x = original_width / mask_width
        scale_y = original_height / mask_height

        x1_orig = max(0, min(original_width, int(round(x * scale_x))))
        y1_orig = max(0, min(original_height, int(round(y * scale_y))))
        x2_orig = max(x1_orig, min(original_width, int(round((x + width) * scale_x))))
        y2_orig = max(y1_orig, min(original_height, int(round((y + height) * scale_y))))

        width_original = x2_orig - x1_orig
        height_original = y2_orig - y1_orig

        region = {
            "region_id": len(regions) + 1,

            "bbox_model": {
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height)
            },

            "bbox_original": {
                "x": x1_orig,
                "y": y1_orig,
                "width": width_original,
                "height": height_original
            },

            "bbox_xyxy": [x1_orig, y1_orig, x2_orig, y2_orig],

            "area_pixels": int(area),

            "area_percentage": round(
                area / total_pixels * 100, 4
            ),

            "centroid_model": {
                "x": round(float(center_x), 2),
                "y": round(float(center_y), 2)
            }
        }

        if prob_map is not None:
            region_probs = prob_map[labels == label_id]
            region["confidence"] = {
                "mean_probability": round(float(region_probs.mean()), 4),
                "max_probability": round(float(region_probs.max()), 4)
            }

        regions.append(region)

    return {
        "number_of_regions": len(regions),
        "regions": regions,
        "total_suspicious_pixels": int(mask.sum()),
        "total_mask_pixels": int(total_pixels),
        "total_suspicious_percentage": round(
            mask.sum() / total_pixels * 100, 4
        )
    }
