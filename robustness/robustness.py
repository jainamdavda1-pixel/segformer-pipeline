import cv2
import numpy as np


def apply_blur(image, kernel_size=5):
    if kernel_size < 3 or kernel_size % 2 == 0:
        raise ValueError("Kernel size must be odd and at least 3.")

    return cv2.GaussianBlur(
        image,
        (kernel_size, kernel_size),
        0
    )


def apply_jpeg_compression(image, quality=40):
    if not 1 <= quality <= 100:
        raise ValueError("JPEG quality must be between 1 and 100.")

    success, encoded = cv2.imencode(
        ".jpg",
        cv2.cvtColor(image, cv2.COLOR_RGB2BGR),
        [cv2.IMWRITE_JPEG_QUALITY, quality]
    )

    if not success:
        raise RuntimeError("JPEG encoding failed.")

    decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR)

    return cv2.cvtColor(decoded, cv2.COLOR_BGR2RGB)


def apply_resize_degradation(image, scale=0.5):
    if not 0 < scale < 1:
        raise ValueError("Scale must be between 0 and 1.")

    height, width = image.shape[:2]

    small = cv2.resize(
        image,
        (max(1, int(width * scale)),
         max(1, int(height * scale))),
        interpolation=cv2.INTER_AREA
    )

    return cv2.resize(
        small,
        (width, height),
        interpolation=cv2.INTER_LINEAR
    )


def apply_gaussian_noise(image, standard_deviation=15):
    if standard_deviation < 0:
        raise ValueError("Noise standard deviation cannot be negative.")

    image_float = image.astype(np.float32)

    noise = np.random.normal(
        0,
        standard_deviation,
        image.shape
    )

    noisy_image = image_float + noise

    return np.clip(
        noisy_image,
        0,
        255
    ).astype(np.uint8)
