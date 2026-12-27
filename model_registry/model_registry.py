
import json
from pathlib import Path


class ModelRegistry:

    def __init__(self, registry_path):

        self.registry_path = Path(registry_path)

        if not self.registry_path.exists():
            raise FileNotFoundError(
                "Model registry does not exist."
            )

        with open(self.registry_path, "r") as file:
            self.registry = json.load(file)

    def get_model_config(self, model_name):

        models = self.registry.get("models", {})

        if model_name not in models:
            raise ValueError(
                f"Unknown model: {model_name}"
            )

        return models[model_name]

    def list_models(self):
        return self.registry.get("models", {})

    def get_default_model(self):
        return self.registry.get("default_model")

    def update_model_status(self, model_name, status):

        if model_name not in self.registry["models"]:
            raise ValueError("Unknown model.")

        allowed_statuses = {
            "training",
            "trained",
            "validated",
            "active",
            "inactive",
            "failed"
        }

        if status not in allowed_statuses:
            raise ValueError("Invalid model status.")

        self.registry["models"][model_name]["status"] = status

        with open(self.registry_path, "w") as file:
            json.dump(self.registry, file, indent=4)
