
from pathlib import Path
import torch


def inspect_checkpoint(checkpoint_path):

    checkpoint_path = Path(checkpoint_path)

    if not checkpoint_path.is_file():
        raise FileNotFoundError(checkpoint_path)

    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=True
    )

    if not isinstance(checkpoint, dict):
        raise ValueError("Unexpected checkpoint format.")

    print("Checkpoint:", checkpoint_path.name)
    print("File size (MB):",
          round(checkpoint_path.stat().st_size / (1024 ** 2), 2))

    print("\nAvailable checkpoint keys:")

    for key, value in checkpoint.items():

        if isinstance(value, dict):
            print(key, "-> dictionary,", len(value), "entries")

        elif isinstance(value, list):
            print(key, "-> list,", len(value), "entries")

        elif hasattr(value, "shape"):
            print(key, "-> tensor,", tuple(value.shape))

        else:
            print(key, "->", type(value).__name__)

    return checkpoint
