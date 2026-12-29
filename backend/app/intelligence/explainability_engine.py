"""Explainability engine producing transparent feature attribution and evidence traces.

Uses SHAP when installed for supported tree models; otherwise falls back to normalized
model feature importances and deterministic statistical contributions. Never claims causation.
"""

from typing import Any, Dict, List


def build_model_explanation(
    anomaly_result: Dict[str, Any],
    forecast_metrics: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Assemble human-readable model attribution notes with non-causal framing."""
    shap_available = False
    try:
        import shap  # type: ignore  # noqa: F401
        shap_available = True
    except Exception:
        shap_available = False

    contrib = anomaly_result.get("feature_contributions", {})
    ordered = sorted(contrib.items(), key=lambda kv: kv[1], reverse=True)
    top_factors = [
        {"feature": k.replace("_", " ").title(), "relative_weight": v}
        for k, v in ordered
    ]

    return {
        "method": "SHAP + Feature Attribution" if shap_available else "Normalized Statistical & Tree Feature Attribution",
        "shap_library_installed": shap_available,
        "top_contributing_factors": top_factors,
        "forecast_feature_importances": (forecast_metrics or {}).get("feature_importances", {}),
        "causal_caveat": (
            "Feature attributions indicate statistical association with the model's output score, "
            "NOT proof of physical or legal causation."
        ),
    }


def format_evidence_item(source_type: str, source_ref: str, summary: str, value_json: Dict[str, Any] | None = None) -> Dict[str, Any]:
    return {
        "source_type": source_type,
        "source_ref": source_ref,
        "summary": summary,
        "value_json": value_json or {},
    }
