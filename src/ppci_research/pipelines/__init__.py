"""Eight explicit pipelines; real model backends require future adapters."""

from .core import (
    CodingPipeline,
    EvaluationPipeline,
    FormalizationPipeline,
    LiteraturePipeline,
    NoveltyPipeline,
    PublicationPipeline,
    TrainingPipeline,
)
from .reproduction import ReproductionPipeline

__all__ = [
    "LiteraturePipeline",
    "NoveltyPipeline",
    "FormalizationPipeline",
    "CodingPipeline",
    "TrainingPipeline",
    "EvaluationPipeline",
    "PublicationPipeline",
    "ReproductionPipeline",
]
