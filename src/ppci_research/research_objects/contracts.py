"""Additive contracts; legacy Phase 0 and frozen Phase 0.5 schemas remain unchanged."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from ppci_research.schemas import Provenance, Record
from ppci_research.utils import now


class TruthType(StrEnum):
    IDEA = "IDEA"
    HYPOTHESIS = "HYPOTHESIS"
    EXTERNAL_CLAIM = "EXTERNAL_CLAIM"
    OBSERVATION = "OBSERVATION"
    EXPERIMENTAL_RESULT = "EXPERIMENTAL_RESULT"
    DERIVED_RESULT = "DERIVED_RESULT"
    SCIENTIFIC_CLAIM = "SCIENTIFIC_CLAIM"


class TruthRecord(Provenance):
    object_id: str
    truth_type: TruthType
    statement: str
    evidence_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def truth_requires_scientific_provenance(self):
        if (
            self.truth_type == TruthType.SCIENTIFIC_CLAIM
            and self.scientific_status != "SCIENTIFIC_RESULT"
        ):
            raise ValueError("Idea or synthetic truth cannot become a scientific claim")
        return self


class ResearchHypothesis(Provenance):
    hypothesis_id: str
    concept_ids: list[str] = Field(min_length=1)
    statement: str
    intervention: str
    comparator: str
    outcome: str
    falsification_rule: str
    scope: str
    status: Literal["UNVALIDATED", "REFUTED", "INCONCLUSIVE"] = "UNVALIDATED"


class ObservableVariable(Record):
    variable_id: str
    name: str
    dtype: str
    shape: str
    units: str
    measurement: str
    limitations: str


class ComputationalOperator(Record):
    operator_id: str
    inputs: list[str]
    outputs: list[str]
    definition: str
    code_target: str | None = None
    status: Literal["CANDIDATE", "SYNTHETIC_IMPLEMENTED", "DEFERRED"] = "CANDIDATE"


class FormalizationSpec(Provenance):
    formalization_id: str
    concept_ids: list[str]
    hypothesis_id: str
    variables: list[ObservableVariable]
    symbols: dict[str, str]
    state_space: str
    equations: dict[str, str]
    objective: str
    constraints: list[str]
    transition: str
    loss: str
    decision_rule: str
    complexity_assumptions: list[str]
    testable_propositions: list[str]
    status: Literal["EXAMPLE_FORMALIZATION", "REFERENCE_FORMALIZATION"] = "EXAMPLE_FORMALIZATION"


class AblationDimension(Record):
    ablation_id: str
    name: str
    changed_module: str
    intervention: str
    comparator: str
    matched_controls: list[str]


class ScalingConfig(Record):
    model_scale: int | None = Field(default=None, ge=0)
    data_scale: int | None = Field(default=None, ge=0)
    test_time_compute_scale: int | None = Field(default=None, ge=0)
    context_scale: int | None = Field(default=None, ge=0)
    reasoning_depth: int | None = Field(default=None, ge=0)
    number_of_operators: int | None = Field(default=None, ge=0)
    memory_capacity: int | None = Field(default=None, ge=0)


class ResearchMethodSpec(Provenance):
    method_id: str
    hypothesis_ids: list[str]
    formalization_id: str
    architecture: str
    modules: list[str]
    interfaces: dict[str, str]
    tensor_shapes: dict[str, str]
    forward_flow: list[str]
    training_objective: str
    inference_algorithm: list[str]
    config: dict
    dependencies: list[str]
    expected_complexity: str
    implementation_status: Literal["SPEC_ONLY", "SYNTHETIC_IMPLEMENTED", "IMPLEMENTED"]
    ablation_dimensions: list[AblationDimension]
    scaling: ScalingConfig


class MethodTrace(Record):
    trace_id: str
    method_id: str
    equation_id: str
    module: str
    callable_name: str
    config_path: str
    config_keys: list[str]
    unit_test: str
    experiment_ids: list[str]
    ablation_ids: list[str]


class DatasetRecord(Provenance):
    dataset_id: str
    revision: str
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    split: str
    count: int = Field(ge=0)
    license: str
    contamination_status: str = "UNKNOWN"


TrainingMode = Literal[
    "SFT",
    "LoRA",
    "QLoRA",
    "DPO",
    "PPO",
    "GRPO",
    "RL",
    "representation_learning",
    "router_training",
    "probe_training",
    "verifier_training",
]


class TrainingConfig(Record):
    training_id: str
    method_id: str
    mode: TrainingMode
    model: str
    model_revision: str
    dataset: str
    dataset_revision: str
    seed: int = Field(ge=0)
    precision: str
    optimizer: str
    lr: float = Field(gt=0)
    scheduler: str
    epochs: float = Field(gt=0)
    batch_size: int = Field(gt=0)
    gradient_accumulation: int = Field(gt=0)
    gpu: str | None = None
    vram_gb: float | None = Field(default=None, ge=0)
    scaling: ScalingConfig = Field(default_factory=ScalingConfig)


class TrainingRun(Provenance):
    run_id: str
    config: TrainingConfig
    status: Literal["PLANNED", "RUNNING", "COMPLETED", "FAILED"] = "PLANNED"
    wall_time_seconds: float | None = Field(default=None, ge=0)
    tokens: int | None = Field(default=None, ge=0)
    checkpoint_hash: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    failure_id: str | None = None

    @model_validator(mode="after")
    def completed_metadata(self):
        if self.status == "COMPLETED" and any(
            x is None for x in [self.wall_time_seconds, self.tokens, self.checkpoint_hash]
        ):
            raise ValueError("Completed training needs actual measurements and checkpoint hash")
        return self


class CheckpointRecord(Provenance):
    checkpoint_id: str
    run_id: str
    model_revision: str
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class EvaluationReport(Provenance):
    evaluation_id: str
    run_id: str
    benchmark_id: str
    domain: Literal[
        "math",
        "logic",
        "science",
        "coding",
        "planning",
        "counterfactual",
        "contradiction",
        "OOD",
        "reasoning_efficiency",
    ]
    metrics: dict[str, float | None]
    units: dict[str, str]
    raw_data_path: str
    raw_data_hash: str
    measurement_notes: dict[str, str]


class FailureRecord(Provenance):
    failure_id: str
    hypothesis_id: str
    method_id: str
    experiment_id: str
    failure_type: Literal[
        "NO_GAIN",
        "UNSTABLE",
        "NON_REPRODUCIBLE",
        "TOO_EXPENSIVE",
        "BASELINE_FAILURE",
        "NOVELTY_COLLISION",
        "DATA_CONTAMINATION",
        "STATISTICALLY_INCONCLUSIVE",
        "IMPLEMENTATION_FAILURE",
    ]
    observation: str
    suspected_reason: str
    evidence_ids: list[str]
    decision: str


class ArtifactRecord(Provenance):
    artifact_id: str
    artifact_type: Literal[
        "Concept",
        "Operationalization",
        "Hypothesis",
        "Formalization",
        "Method",
        "Code",
        "Dataset",
        "Benchmark",
        "Experiment",
        "Run",
        "Result",
        "Statistics",
        "Evidence",
        "Claim",
        "Figure",
        "Table",
        "Paper",
        "Review",
        "Trace",
        "Failure",
    ]
    version: str
    status: str
    path: str
    hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_at: str = Field(default_factory=now)
    updated_at: str = Field(default_factory=now)
    dependencies: list[str] = Field(default_factory=list)
    truth_type: TruthType | None = None


class ReproductionManifest(Provenance):
    experiment_id: str
    method_id: str
    dataset_id: str
    dataset_revision: str
    model_revision: str
    config: dict
    config_hash: str
    seed: int
    environment: dict
    code_hashes: dict[str, str]
    input_hashes: dict[str, str]
    runner: Literal["synthetic_adaptive_v1"]
    expected_result_hash: str | None = None


class ClaimStage(StrEnum):
    PROPOSED = "PROPOSED"
    EVIDENCE_PENDING = "EVIDENCE_PENDING"
    EMPIRICALLY_SUPPORTED = "EMPIRICALLY_SUPPORTED"
    STATISTICALLY_SUPPORTED = "STATISTICALLY_SUPPORTED"
    REVIEWED = "REVIEWED"
    PAPER_ELIGIBLE = "PAPER_ELIGIBLE"
    REFUTED = "REFUTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class ResearchClaim(Provenance):
    claim_id: str
    statement: str
    truth_type: TruthType = TruthType.HYPOTHESIS
    stage: ClaimStage = ClaimStage.PROPOSED
    evidence_ids: list[str] = Field(default_factory=list)
    legacy_claim_id: str | None = None

    @model_validator(mode="after")
    def prevent_synthetic_promotion(self):
        if self.scientific_status != "SCIENTIFIC_RESULT" and (
            self.truth_type == TruthType.SCIENTIFIC_CLAIM
            or self.stage
            in {
                ClaimStage.EMPIRICALLY_SUPPORTED,
                ClaimStage.STATISTICALLY_SUPPORTED,
                ClaimStage.REVIEWED,
                ClaimStage.PAPER_ELIGIBLE,
            }
        ):
            raise ValueError("Synthetic/conceptual claim cannot carry scientific support states")
        return self


class ClaimTransition(Record):
    event_id: str
    claim_id: str
    statement_hash: str
    source: ClaimStage
    target: ClaimStage
    evidence_ids: list[str]
    timestamp: str = Field(default_factory=now)
    reason: str


class VisualArtifact(Provenance):
    artifact_id: str
    source_data: str
    source_script: str
    figure_config: str
    input_hashes: dict[str, str]
    output_hashes: dict[str, str]
    claim_ids: list[str]
