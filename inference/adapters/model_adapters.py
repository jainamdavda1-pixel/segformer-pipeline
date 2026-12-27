import numpy as np
import torch
import torch.nn.functional as F


def _prepare_input(model_input, device):
    if not isinstance(model_input, np.ndarray):
        raise TypeError("model_input must be a NumPy array.")
    if model_input.shape != (3, 512, 512):
        raise ValueError(f"Expected input shape (3, 512, 512), got {model_input.shape}.")
    if not np.isfinite(model_input).all():
        raise ValueError("Input contains NaN or infinity.")
    return torch.from_numpy(model_input.astype(np.float32, copy=False)).unsqueeze(0).to(device)


def predict_unet_probability(model, model_input, device="cpu"):
    model.eval()
    inputs = _prepare_input(model_input, device)
    with torch.inference_mode():
        logits = model(inputs)
        if logits.ndim != 4 or logits.shape[0] != 1 or logits.shape[1] != 1:
            raise ValueError(f"Unexpected U-Net output shape: {tuple(logits.shape)}")
        if logits.shape[-2:] != (512, 512):
            logits = F.interpolate(logits, size=(512, 512), mode="bilinear", align_corners=False)
        result = torch.sigmoid(logits)[0, 0].float().cpu().numpy()
    if not np.isfinite(result).all():
        raise ValueError("U-Net prediction contains invalid values.")
    return result.astype(np.float32, copy=False)


def predict_segformer_probability(model, model_input, device="cpu"):
    model.eval()
    inputs = _prepare_input(model_input, device)
    with torch.inference_mode():
        outputs = model(pixel_values=inputs)
        logits = outputs.logits
        if logits.ndim != 4 or logits.shape[0] != 1 or logits.shape[1] != 2:
            raise ValueError(f"Unexpected SegFormer output shape: {tuple(logits.shape)}")
        logits = F.interpolate(logits, size=(512, 512), mode="bilinear", align_corners=False)
        result = torch.softmax(logits, dim=1)[0, 1].float().cpu().numpy()
    if not np.isfinite(result).all():
        raise ValueError("SegFormer prediction contains invalid values.")
    return result.astype(np.float32, copy=False)


class SegmentationPredictor:
    def __init__(self, model, architecture, device="cpu", model_version=None,
                 is_trained_model=False, model_name=None):
        architecture = architecture.lower()
        if architecture not in ("unet", "segformer"):
            raise ValueError("Architecture must be 'unet' or 'segformer'.")
        if is_trained_model and not model_version:
            raise ValueError("A trained model must have a version identifier.")
        self.model = model
        self.architecture = architecture
        self.device = str(device)
        self.model_name = model_name or ("SegFormer-B0" if architecture == "segformer" else "U-Net-ResNet34")
        self.model_version = model_version or "unversioned"
        self.is_trained_model = bool(is_trained_model)
        self.model.to(self.device).eval()

    def __call__(self, model_input):
        if self.architecture == "unet":
            return predict_unet_probability(self.model, model_input, self.device)
        return predict_segformer_probability(self.model, model_input, self.device)
