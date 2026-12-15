"""Model registry facade used by the plan entry point ``ml/models.py``."""

from app.services.ml.registry import (
    SCHEMA_VERSION,
    FeatureSchemaMismatchError,
    ModelNotFoundError,
    PromotionError,
    canonical_feature_columns,
    list_models,
    promote_model,
    register_model,
    register_model_from_run,
    reject_model,
)

__all__ = [
    "SCHEMA_VERSION",
    "FeatureSchemaMismatchError",
    "ModelNotFoundError",
    "PromotionError",
    "canonical_feature_columns",
    "list_models",
    "promote_model",
    "reject_model",
    "register_model",
    "register_model_from_run",
]