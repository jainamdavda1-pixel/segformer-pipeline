import cv2
import numpy as np


def generate_probability_heatmap(
    probability_map,
    original_width,
    original_height
):
    """
    Convert a pixel-level probability map into a colour heatmap.
    """

    if probability_map is None or probability_map.ndim != 2:
        raise ValueError("Expected a valid 2D probability map.")

    if not np.isfinite(probability_map).all():
        raise ValueError("Probability map contains NaN or infinity.")

    if probability_map.min() < 0 or probability_map.max() > 1:
        raise ValueError("Probabilities must be between 0 and 1.")

    if original_width <= 0 or original_height <= 0:
        raise ValueError("Invalid output dimensions.")

    resized_probability = cv2.resize(
        probability_map.astype(np.float32),
        (original_width, original_height),
        interpolation=cv2.INTER_LINEAR
    )

    # Convert probability values into 8-bit intensity
    intensity_map = np.uint8(
        np.clip(resized_probability, 0, 1) * 255
    )

    # OpenCV applies the colour map in BGR format
    heatmap_bgr = cv2.applyColorMap(
        intensity_map,
        cv2.COLORMAP_JET
    )

    heatmap_rgb = cv2.cvtColor(
        heatmap_bgr,
        cv2.COLOR_BGR2RGB
    )

    return {
        "probability_map": resized_probability,
        "heatmap": heatmap_rgb
    }


def generate_heatmap_overlay(
    original_image,
    heatmap,
    alpha=0.45
):
    """
    Blend a heatmap with the original document.

    alpha controls heatmap visibility.
    """

    if original_image is None or heatmap is None:
        raise ValueError("Images cannot be empty.")

    if original_image.shape != heatmap.shape:
        raise ValueError("Original image and heatmap dimensions must match.")

    if not 0 <= alpha <= 1:
        raise ValueError("Alpha must be between 0 and 1.")

    original = original_image.astype(np.float32)
    coloured_heatmap = heatmap.astype(np.float32)

    overlay = (
        (1 - alpha) * original
        + alpha * coloured_heatmap
    )

    return np.clip(overlay, 0, 255).astype(np.uint8)
