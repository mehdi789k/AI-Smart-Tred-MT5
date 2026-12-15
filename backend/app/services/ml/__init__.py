"""Leakage-safe ML training utilities (P5-T2).

This package wraps the pure pandas/numpy helpers from ``ml`` and adds the
training loop, artifact serialization with a hard size guard, and persistence.
"""

from app.services.ml.train import (
    MAX_MODEL_BYTES,
    InsufficientTrainingDataError,
    ModelTooLargeError,
    TrainedModel,
    build_training_set,
    deserialize_model,
    serialize_model,
    train_and_persist,
    train_model,
)

__all__ = [
    "MAX_MODEL_BYTES",
    "InsufficientTrainingDataError",
    "ModelTooLargeError",
    "TrainedModel",
    "build_training_set",
    "deserialize_model",
    "serialize_model",
    "train_and_persist",
    "train_model",
]