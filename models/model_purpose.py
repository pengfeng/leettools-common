from enum import Enum


class ModelPurpose(str, Enum):
    """High-level purposes for model selection."""

    INFERENCE = "inference"
    CODE = "code"
    CHAT = "chat"
    PLAN = "plan"
