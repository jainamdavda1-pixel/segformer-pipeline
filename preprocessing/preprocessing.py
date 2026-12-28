
import os
import cv2
import numpy as np
from PIL import Image

IMAGE_SIZE = 512
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)



# Document validation configuration
MAX_FILE_SIZE_MB = 20
MAX_IMAGE_PIXELS = 40_000_000
MIN_IMAGE_DIMENSION = 100
SUPPORTED_FORMATS = {"JPEG", "PNG", "TIFF", "BMP"}


def validate_document_image(image_path):

    result = {
        "valid": False,
        "filename": os.path.basename(image_path),
        "format": None,
        "width": None,
        "height": None,
        "mode": None,
        "file_size_mb": None,
        "warnings": [],
        "errors": []
    }

    # 1. Check file existence and explicit PDF rejection
    if not os.path.isfile(image_path):
        result["errors"].append("File does not exist.")
        return result

    if str(image_path).lower().endswith(".pdf"):
        result["errors"].append(
            "PDF files are not directly supported by the image model. "
            "Render each PDF page to an image (PNG, JPEG, TIFF, or BMP) before inference, "
            "preserving page numbers and dimensions."
        )
        return result

    # 2. Check file size
    file_size = os.path.getsize(image_path)
    file_size_mb = file_size / (1024 * 1024)

    result["file_size_mb"] = round(file_size_mb, 3)

    if file_size_mb > MAX_FILE_SIZE_MB:
        result["errors"].append(
            "File exceeds maximum allowed size."
        )
        return result

    # 3. Open and verify image
    try:
        with Image.open(image_path) as img:

            result["format"] = img.format
            result["width"] = img.width
            result["height"] = img.height
            result["mode"] = img.mode

            if img.format not in SUPPORTED_FORMATS:
                result["errors"].append(
                    "Unsupported image format."
                )
                return result

            if img.width * img.height > MAX_IMAGE_PIXELS:
                result["errors"].append(
                    "Image dimensions exceed allowed pixel limit."
                )
                return result

            if min(img.width, img.height) < MIN_IMAGE_DIMENSION:
                result["errors"].append(
                    "Image dimensions are too small."
                )
                return result

            img.verify()

        # Reopen after verify and ensure RGB conversion works
        with Image.open(image_path) as img:
            rgb_image = img.convert("RGB")
            rgb_image.load()

        result["valid"] = True
        result["rgb_shape"] = (
            rgb_image.height,
            rgb_image.width,
            3
        )

    except Exception as e:
        result["errors"].append(
            f"Invalid or corrupted image: {str(e)}"
        )

    return result


def preprocess_document_image(image_path):

    # First validate the uploaded image
    validation = validate_document_image(image_path)

    if not validation["valid"]:
        raise ValueError(validation["errors"])

    # Load original image
    with Image.open(image_path) as img:
        original_image = np.array(img.convert("RGB"))

    original_height, original_width = original_image.shape[:2]

    # Resize exactly as during model training
    resized_image = cv2.resize(
        original_image,
        (IMAGE_SIZE, IMAGE_SIZE),
        interpolation=cv2.INTER_LINEAR
    )

    # Convert pixel values from 0-255 to 0-1
    normalized_image = resized_image.astype(
        np.float32
    ) / 255.0

    # Apply ImageNet normalization
    normalized_image = (
        normalized_image - IMAGENET_MEAN
    ) / IMAGENET_STD

    # Convert HWC to CHW
    model_input = np.transpose(
        normalized_image,
        (2, 0, 1)
    )

    return {
        "model_input": model_input.astype(np.float32),
        "original_image": original_image,
        "original_width": original_width,
        "original_height": original_height,
        "model_width": IMAGE_SIZE,
        "model_height": IMAGE_SIZE,
        "validation": validation
    }
