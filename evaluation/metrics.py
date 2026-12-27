import numpy as np


def calculate_segmentation_metrics(
    predicted_mask,
    ground_truth_mask,
    threshold=0.5,
    epsilon=1e-7
):
    """
    Calculate pixel-level segmentation metrics.

    predicted_mask:
        Probability map with values between 0 and 1,
        or a binary mask.

    ground_truth_mask:
        Binary ground-truth mask containing 0 and 1,
        or 0 and 255.
    """

    if predicted_mask.shape != ground_truth_mask.shape:
        raise ValueError("Prediction and ground truth shapes differ.")

    if predicted_mask.ndim != 2:
        raise ValueError("Expected 2D masks.")

    if not np.isfinite(predicted_mask).all():
        raise ValueError("Prediction contains NaN or infinity.")

    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between 0 and 1.")

    prediction = (
        predicted_mask >= threshold
    ).astype(np.uint8)

    ground_truth = (
        ground_truth_mask > 0
    ).astype(np.uint8)

    tp = int(np.sum((prediction == 1) & (ground_truth == 1)))
    fp = int(np.sum((prediction == 1) & (ground_truth == 0)))
    fn = int(np.sum((prediction == 0) & (ground_truth == 1)))
    tn = int(np.sum((prediction == 0) & (ground_truth == 0)))

    dice = (2 * tp) / (2 * tp + fp + fn + epsilon)

    iou = tp / (tp + fp + fn + epsilon)

    precision = tp / (tp + fp + epsilon)

    recall = tp / (tp + fn + epsilon)

    f1 = (
        2 * precision * recall
        / (precision + recall + epsilon)
    )

    pixel_fpr = fp / (fp + tn + epsilon)

    return {
        "dice": float(dice),
        "iou": float(iou),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "pixel_fpr": float(pixel_fpr),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn
    }


def calculate_genuine_document_fpr(
    predicted_probability_maps,
    ground_truth_masks,
    threshold=0.5,
    pixel_threshold=0.0
):
    """
    Calculate the proportion of genuine documents
    that have at least one predicted suspicious pixel.

    pixel_threshold can be increased to require a minimum
    number of predicted pixels before flagging a document.
    """

    if len(predicted_probability_maps) != len(ground_truth_masks):
        raise ValueError("Prediction and ground-truth counts differ.")

    genuine_count = 0
    false_positive_documents = 0

    for prediction, ground_truth in zip(
        predicted_probability_maps,
        ground_truth_masks
    ):

        if prediction.shape != ground_truth.shape:
            raise ValueError("Image dimensions do not match.")

        is_genuine = not np.any(ground_truth > 0)

        if not is_genuine:
            continue

        genuine_count += 1

        predicted_mask = prediction >= threshold

        if np.sum(predicted_mask) > pixel_threshold:
            false_positive_documents += 1

    if genuine_count == 0:
        return {
            "genuine_documents": 0,
            "false_positive_documents": 0,
            "document_fpr": None
        }

    return {
        "genuine_documents": genuine_count,
        "false_positive_documents": false_positive_documents,
        "document_fpr": (
            false_positive_documents / genuine_count
        )
    }
