"""Validated storage contracts. Unknown scientific fields remain None."""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ppci_research.utils import canonical_hash, now


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, allow_inf_nan=False)


class Provenance(Record):
    scientific_status: Literal["DEMO", "CONCEPTUAL", "SCIENTIFIC_RESULT"] = "CONCEPTUAL"
    labels: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def demo_labels(self):
        if self.scientific_status == "DEMO" and not {
            "DEMO",
            "SYNTHETIC",
            "NOT_A_RESEARCH_RESULT",
        }.issubset(self.labels):
            raise ValueError("DEMO requires explicit synthetic labels")
        return self


DEMO = {"scientific_status": "DEMO", "labels": ["DEMO", "SYNTHETIC", "NOT_A_RESEARCH_RESULT"]}
Verification = Literal["UNKNOWN", "UNVERIFIED", "VERIFIED", "REJECTED"]


class PaperRecord(Provenance):
    paper_id: str = Field(min_length=1)
    title: str | None = None
    authors: list[str] | None = None
    year: int | None = Field(default=None, ge=1400, le=2200)
    venue: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    url: str | None = None
    research_question: str | None = None
    problem_definition: str | None = None
    core_idea: str | None = None
    architecture: str | None = None
    algorithm: str | None = None
    training_method: str | None = None
    inference_method: str | None = None
    datasets: list[str] | None = None
    benchmarks: list[str] | None = None
    baselines: list[str] | None = None
    main_results: dict[str, Any] | None = None
    compute: dict[str, Any] | None = None
    model_scale: str | None = None
    claimed_novelty: str | None = None
    audited_novelty: str | None = None
    limitations: list[str] | None = None
    code_available: bool | None = None
    checkpoint_available: bool | None = None
    reproducibility_score: float | None = Field(default=None, ge=0, le=1)
    relation_to_ppci: str | None = None
    threat_level: int | None = Field(default=None, ge=0, le=4)
    source_type: str = "UNKNOWN"
    verification_status: Verification = "UNKNOWN"
    created_at: str = Field(default_factory=now)
    updated_at: str = Field(default_factory=now)


class NoveltyEntry(Provenance):
    method_id: str = Field(min_length=1)
    method_name: str | None = None
    dynamic_routing: bool | None = None
    latent_reasoning: bool | None = None
    conflict_signal: bool | None = None
    cognitive_operators: bool | None = None
    adaptive_depth: bool | None = None
    memory: bool | None = None
    verifier: bool | None = None
    rl_training: bool | None = None
    test_time_compute: bool | None = None
    reasoning_efficiency: bool | None = None
    relation_to_ppci: str | None = None
    overlap_summary: str | None = None
    threat_level: int | None = Field(default=None, ge=0, le=4)
    evidence_ids: list[str] = Field(default_factory=list)
    verification_status: Verification = "UNKNOWN"


class NoveltyAuditResult(Record):
    status: Literal["PASS", "REVISE", "THREATENED", "KILL", "INSUFFICIENT_EVIDENCE"]
    evidence_ids: list[str] = Field(default_factory=list)
    rationale: str = Field(min_length=1)
    coverage_reviewed: bool = False


class SourceType(StrEnum):
    PRIMARY_PAPER = "PRIMARY_PAPER"
    OFFICIAL_CODE = "OFFICIAL_CODE"
    OFFICIAL_MODEL_CARD = "OFFICIAL_MODEL_CARD"
    EXPERIMENT_RUN = "EXPERIMENT_RUN"
    BENCHMARK = "BENCHMARK"
    DERIVED_ANALYSIS = "DERIVED_ANALYSIS"
    HUMAN_NOTE = "HUMAN_NOTE"
    OTHER = "OTHER"


class EvidenceRecord(Provenance):
    evidence_id: str = Field(min_length=1)
    source_type: SourceType
    source_id: str = Field(min_length=1)
    source_location: str = Field(min_length=1)
    paper_id: str | None = None
    experiment_id: str | None = None
    content_summary: str = Field(min_length=1)
    verification_status: Verification = "UNVERIFIED"
    confidence: float | None = Field(default=None, ge=0, le=1)
    created_at: str = Field(default_factory=now)


class StatisticalSupport(Record):
    method: str = Field(min_length=1)
    sample_size: int = Field(ge=2)
    seed_count: int = Field(ge=2)
    analysis_evidence_id: str = Field(min_length=1)
    reviewed: bool = False


class ClaimRecord(Provenance):
    claim_id: str = Field(min_length=1)
    claim_text: str = Field(min_length=1)
    claim_type: Literal["RESULT", "LITERATURE", "HYPOTHESIS"]
    evidence_ids: list[str] = Field(default_factory=list)
    experiment_ids: list[str] = Field(default_factory=list)
    status: Literal["SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "REJECTED"] = "UNSUPPORTED"
    statistical_support: StatisticalSupport | None = None
    created_at: str = Field(default_factory=now)
    updated_at: str = Field(default_factory=now)


class ResearchStage(StrEnum):
    INFRASTRUCTURE = "INFRASTRUCTURE"
    LITERATURE_MAPPING = "LITERATURE_MAPPING"
    NOVELTY_AUDIT = "NOVELTY_AUDIT"
    HYPOTHESIS_FORMULATION = "HYPOTHESIS_FORMULATION"
    BASELINE_REPRODUCTION = "BASELINE_REPRODUCTION"
    METHOD_DEVELOPMENT = "METHOD_DEVELOPMENT"
    PILOT_EXPERIMENT = "PILOT_EXPERIMENT"
    MAIN_EXPERIMENT = "MAIN_EXPERIMENT"
    ABLATION = "ABLATION"
    SCALING = "SCALING"
    ANALYSIS = "ANALYSIS"
    PAPER_DRAFT = "PAPER_DRAFT"
    INTERNAL_REVIEW = "INTERNAL_REVIEW"
    REVISION = "REVISION"
    SUBMISSION_READY = "SUBMISSION_READY"
    REJECTED_DIRECTION = "REJECTED_DIRECTION"


class HypothesisState(Record):
    hypothesis_id: str
    title: str
    version: int = Field(default=1, ge=1)
    status: Literal["UNVALIDATED", "TESTING", "SUPPORTED", "REJECTED"] = "UNVALIDATED"
    novelty_status: Literal["UNKNOWN", "PASS", "REVISE", "KILL"] = "UNKNOWN"


class ResearchState(Record):
    project_name: str = "PPCI Research OS"
    research_question: str
    phase: int = Field(default=0, ge=0)
    state: ResearchStage = ResearchStage.INFRASTRUCTURE
    hypothesis_version: int = Field(default=1, ge=1)
    active_hypotheses: list[str] = Field(default_factory=lambda: ["H-A", "H-B", "H-C"])
    closest_competitors: list[str] = Field(default_factory=list)
    novelty_status: str = "UNKNOWN"
    active_experiments: list[str] = Field(default_factory=list)
    confirmed_results: list[str] = Field(default_factory=list)
    failed_results: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    paper_claims: list[str] = Field(default_factory=list)
    last_updated: str = Field(default_factory=now)


class ResearchEvent(Record):
    event_id: str
    timestamp: str = Field(default_factory=now)
    actor: str
    action: str
    before_hash: str | None
    after: ResearchState


class StateTransition(Record):
    source: ResearchStage
    target: ResearchStage
    gate: str | None = None


class AcceptanceCriterion(Record):
    criterion_id: str
    description: str = Field(min_length=1)
    passed: bool = False


class TaskRubric(Record):
    criteria: list[AcceptanceCriterion] = Field(min_length=1)


class ResearchTask(Record):
    task_id: str
    task_type: str
    dependencies: list[str] = Field(default_factory=list)
    inputs: dict[str, Any] = Field(default_factory=dict)
    outputs: dict[str, Any] = Field(default_factory=dict)
    status: Literal["PENDING", "READY", "RUNNING", "PASSED", "FAILED", "BLOCKED"] = "PENDING"
    acceptance_criteria: TaskRubric
    artifact_paths: list[str] = Field(default_factory=list)


class ExperimentConfig(Record):
    experiment_id: str
    method: str
    model: str
    dataset: str
    seed: int = Field(ge=0)
    hyperparameters: dict[str, Any] = Field(default_factory=dict)
    device: str = "cpu"
    precision: str = "float64"
    git_commit: str | None = None
    code_version: str
    config_hash: str | None = None

    def digest(self):
        return canonical_hash(self.model_dump(exclude={"config_hash"}))

    @model_validator(mode="after")
    def hash_matches(self):
        if self.config_hash is not None and self.config_hash != self.digest():
            raise ValueError("Configuration hash mismatch")
        return self


class ExperimentResult(Provenance):
    accuracy: float | None = Field(default=None, ge=0, le=1)
    pass_at_k: float | None = Field(default=None, ge=0, le=1)
    reasoning_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    latency_ms: float | None = Field(default=None, ge=0)
    peak_vram_mb: float | None = Field(default=None, ge=0)
    flops_estimate: float | None = Field(default=None, ge=0)
    custom_metrics: dict[str, float] = Field(default_factory=dict)
    status: Literal["COMPLETED", "FAILED", "PENDING"]


class ExperimentManifest(Provenance):
    config: ExperimentConfig
    result: ExperimentResult
    data_path: str
    code_path: str
    data_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    code_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    artifact_hashes: dict[str, str]
    created_at: str = Field(default_factory=now)
    baseline_reproduced: bool = False
    reviewed: bool = False

    @model_validator(mode="after")
    def consistent(self):
        if self.config.config_hash is None:
            raise ValueError("Manifest requires configuration hash")
        if self.result.scientific_status != self.scientific_status:
            raise ValueError("Manifest/result provenance mismatch")
        if not self.artifact_hashes:
            raise ValueError("Manifest requires artifacts")
        return self


class BenchmarkExample(Provenance):
    example_id: str
    input: str
    reference: str


class ModelPrediction(Provenance):
    example_id: str
    output: str


class EvaluationResult(Provenance):
    accuracy: float = Field(ge=0, le=1)
    count: int = Field(gt=0)


class FigureRecord(Provenance):
    figure_id: str
    title: str
    source_script: str
    input_data: list[str]
    output_files: list[str]
    status: Literal["GENERATED", "OPTIONAL_MISSING"]
    created_at: str = Field(default_factory=now)


class ReviewOutput(Record):
    review_id: str
    reviewer_type: Literal["R1 Novelty Reviewer", "R2 Method Reviewer", "R3 Experiment Reviewer"]
    summary: str
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    major_concerns: list[str] = Field(default_factory=list)
    minor_concerns: list[str] = Field(default_factory=list)
    novelty_concerns: list[str] = Field(default_factory=list)
    method_concerns: list[str] = Field(default_factory=list)
    experiment_concerns: list[str] = Field(default_factory=list)
    required_actions: list[str] = Field(default_factory=list)
    blocking_issues: list[str] = Field(default_factory=list)
    recommendation: Literal[
        "ACCEPT_INTERNAL",
        "WEAK_ACCEPT_INTERNAL",
        "REVISE",
        "MAJOR_REVISE",
        "KILL_DIRECTION",
        "INSUFFICIENT_EVIDENCE",
    ]
    confidence: float = Field(ge=0, le=1)
