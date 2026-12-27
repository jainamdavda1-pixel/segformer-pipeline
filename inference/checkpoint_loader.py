from pathlib import Path
import re
import torch


def extract_model_state(checkpoint):
    if not isinstance(checkpoint, dict):
        raise ValueError("Checkpoint must be a dictionary.")
    for key in ("model_state_dict", "model", "state_dict"):
        state = checkpoint.get(key)
        if isinstance(state, dict):
            # Handle DataParallel checkpoints without changing ordinary keys.
            if state and all(k.startswith("module.") for k in state):
                state = {k.removeprefix("module."): v for k, v in state.items()}
            return state
    if checkpoint and all(isinstance(v, torch.Tensor) for v in checkpoint.values()):
        return checkpoint
    raise ValueError("Could not locate model weights in checkpoint.")


def build_unet():
    import segmentation_models_pytorch as smp
    return smp.Unet(
        encoder_name="resnet34", encoder_weights=None,
        in_channels=3, classes=1, activation=None
    )


def build_segformer(config_name="nvidia/mit-b0"):
    """Build the same two-class MiT-B0 SegFormer architecture used in training."""
    from transformers import SegformerConfig, SegformerForSemanticSegmentation
    kwargs = dict(
        num_labels=2,
        id2label={0: "non_tampered", 1: "tampered"},
        label2id={"non_tampered": 0, "tampered": 1}
    )
    try:
        config = SegformerConfig.from_pretrained(config_name, **kwargs)
    except OSError:
        config = SegformerConfig.from_pretrained(config_name, local_files_only=True, **kwargs)
    return SegformerForSemanticSegmentation(config)


def _remap_segformer_state_dict(state_dict, model_state_dict):
    """Map transformers v5 SegFormer keys to v4 keys when needed, preserving strict loading."""
    has_v5_keys = any(k.startswith("segformer.stages.") for k in state_dict)
    expects_v4_keys = any(k.startswith("segformer.encoder.") for k in model_state_dict)
    if not (has_v5_keys and expects_v4_keys):
        return state_dict

    remapped = {}
    for k, v in state_dict.items():
        nk = re.sub(r"^segformer\.stages\.(\d+)\.patch_embeddings\.", r"segformer.encoder.patch_embeddings.\1.", k)
        nk = re.sub(r"^segformer\.stages\.(\d+)\.layer_norm\.", r"segformer.encoder.layer_norm.\1.", nk)
        nk = re.sub(r"^segformer\.stages\.(\d+)\.blocks\.(\d+)\.", r"segformer.encoder.block.\1.\2.", nk)
        nk = nk.replace(".layernorm_before.", ".layer_norm_1.")
        nk = nk.replace(".layernorm_after.", ".layer_norm_2.")
        nk = nk.replace(".attention.q_proj.", ".attention.self.query.")
        nk = nk.replace(".attention.k_proj.", ".attention.self.key.")
        nk = nk.replace(".attention.v_proj.", ".attention.self.value.")
        nk = nk.replace(".attention.o_proj.", ".attention.output.dense.")
        nk = nk.replace(".attention.sequence_reduction.sequence_reduction.", ".attention.self.sr.")
        nk = nk.replace(".attention.sequence_reduction.layer_norm.", ".attention.self.layer_norm.")
        nk = nk.replace(".mlp.fc1.", ".mlp.dense1.")
        nk = nk.replace(".mlp.fc2.", ".mlp.dense2.")
        nk = nk.replace("decode_head.linear_projections.", "decode_head.linear_c.")
        remapped[nk] = v
    return remapped


def load_trained_model(checkpoint_path, architecture, device="cpu"):
    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")
    architecture = architecture.lower()
    if architecture == "unet":
        model = build_unet()
    elif architecture == "segformer":
        model = build_segformer()
    else:
        raise ValueError("Architecture must be 'unet' or 'segformer'.")

    # weights_only=True avoids unpickling arbitrary Python objects.
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    state_dict = extract_model_state(checkpoint)
    if architecture == "segformer":
        state_dict = _remap_segformer_state_dict(state_dict, model.state_dict())
    model.load_state_dict(state_dict, strict=True)
    model.to(device).eval()
    metadata = {
        "epoch": checkpoint.get("epoch") if isinstance(checkpoint, dict) else None,
        "best_val_dice": checkpoint.get("best_val_dice") if isinstance(checkpoint, dict) else None
    }
    return model, metadata
