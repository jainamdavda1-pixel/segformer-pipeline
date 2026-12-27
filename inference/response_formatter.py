def create_backend_response(result, artifact_paths=None):
    if result.get("status") != "success":
        raise ValueError("Cannot format an unsuccessful analysis.")
    localisation = result["localisation"]
    document = result["document"]
    return {
        "status": result["status"],
        "assessment": result["assessment"],
        "model": {
            "name": result["model"],
            "is_trained_model": bool(result.get("model_is_real", False)),
            "version": result.get("model_version"),
            "threshold": result.get("threshold")
        },
        "document": document,
        "localisation": {
            "number_of_regions": localisation["number_of_regions"],
            "regions": localisation["regions"],
            "total_suspicious_pixels": localisation["total_suspicious_pixels"],
            "total_suspicious_percentage": localisation["total_suspicious_percentage"]
        },
        "artifacts": artifact_paths or {},
        "limitations": result.get("limitations", []),
        "warnings": result.get("warnings", []),
        "interpretation_warning": (
            "Visual predictions identify regions for further review; they do not independently establish fraud or authenticity."
        )
    }
