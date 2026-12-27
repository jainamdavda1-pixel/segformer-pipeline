from pathlib import Path
import torch
from model_registry.model_registry import ModelRegistry
from inference.checkpoint_loader import load_trained_model
from inference.adapters.model_adapters import SegmentationPredictor

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = PROJECT_ROOT / "model_registry" / "model_registry.json"


def select_device(preferred=None):
    if preferred:
        preferred_norm = str(preferred).strip().lower()
        if preferred_norm == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested but is not available.")
        if preferred_norm == "mps" and not (hasattr(torch.backends, "mps") and torch.backends.mps.is_available()):
            raise RuntimeError("MPS was requested but is not available.")
        return torch.device(preferred_norm)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def load_default_predictor(model_name=None, device=None):
    registry = ModelRegistry(REGISTRY_PATH)
    selected = model_name or registry.get_default_model()
    if not selected:
        raise RuntimeError("No default model is configured in model_registry.json.")
    config = registry.get_model_config(selected)
    checkpoint_value = config.get("checkpoint_path")
    if not checkpoint_value:
        raise RuntimeError(f"No checkpoint configured for model '{selected}'.")
    checkpoint_path = Path(checkpoint_value)
    if not checkpoint_path.is_absolute():
        checkpoint_path = PROJECT_ROOT / checkpoint_path
    runtime_device = select_device(str(device) if device else None)
    model, metadata = load_trained_model(checkpoint_path, config["architecture"], runtime_device)
    version = config.get("version", selected)
    predictor = SegmentationPredictor(
        model=model,
        architecture=config["architecture"],
        device=runtime_device,
        model_version=version,
        model_name=config.get("model_name", selected),
        is_trained_model=True
    )
    predictor.checkpoint_path = str(checkpoint_path)
    predictor.checkpoint_metadata = metadata
    predictor.threshold = float(config.get("threshold", 0.5))
    return predictor
