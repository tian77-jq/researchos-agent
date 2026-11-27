from typing import Literal

from pydantic import Field, model_validator

from ppci_research.schemas import Record


class VariableRecord(Record):
    variable_id: str
    symbol: str
    meaning: str
    domain: str
    shape: str
    units: str
    observable: bool
    estimator: str | None = None


class AssumptionRecord(Record):
    assumption_id: str
    statement: str
    failure_test: str
    consequence: str


class EquationRecord(Record):
    equation_id: str
    name: str
    latex: str
    purpose: str
    input_variables: list[str]
    output_variables: list[str]
    source_concept_ids: list[str]
    inherited_from_methods: list[str]
    related_prior_work: list[str]
    learnable_parameters: list[str]
    observable_variables: list[str]
    latent_variables: list[str]
    training_role: str
    inference_role: str
    differentiable: bool
    computable: bool
    implementable: bool
    code_target: str | None
    assumptions: list[str]
    failure_modes: list[str]
    novelty_status: Literal["INHERITED", "UNKNOWN", "THREATENED", "NOT_NEW"]
    evidence_ids: list[str]
    status: Literal["PROPOSED", "UNDER_REVIEW", "REVISED", "ACCEPTED_FOR_V01", "REJECTED"]
    disposition: Literal["KEEP", "MERGE", "DEFER", "REJECT"]
    dependencies: list[str] = Field(default_factory=list)
    tensor_shape: str
    loss: str
    unit_test: str | None
    complexity: str
    falsification: str
    review_answers: dict[str, str]


class PropositionRecord(Record):
    proposition_id: str
    statement: str
    assumptions: list[str]
    proof: str
    scope: Literal["DEFINITIONAL", "FINITE_STATE", "COUNTEREXAMPLE"]
    scientific_claim: bool = False


class FormalizationReview(Record):
    review_id: str
    round_id: int = Field(ge=1, le=5)
    reviewer_type: Literal["MATHEMATICAL", "NOVELTY", "IMPLEMENTATION"]
    equation_ids: list[str]
    issues: list[str]
    changes_required: list[str]
    decision: Literal["REVISE", "PASS_WITH_LIMITATIONS", "NOVELTY_THREATENED", "NOT_IMPLEMENTABLE"]
    review_mode: str = "Same-assistant adversarial analysis plus deterministic checks; not independent human review"


class FormalizationRecord(Record):
    version: str
    variables: list[VariableRecord]
    equations: list[EquationRecord]
    assumptions: list[AssumptionRecord]
    propositions: list[PropositionRecord]

    @model_validator(mode="after")
    def integrity(self):
        def unique(items):
            if len(items) != len(set(items)):
                raise ValueError("Duplicate registry identifier or symbol")

        unique([v.symbol for v in self.variables])
        unique([v.variable_id for v in self.variables])
        unique([e.equation_id for e in self.equations])
        unique([a.assumption_id for a in self.assumptions])
        variables = {v.variable_id for v in self.variables}
        assumptions = {a.assumption_id for a in self.assumptions}
        graph = {e.equation_id: set(e.dependencies) for e in self.equations}
        for e in self.equations:
            if (
                not set(
                    e.input_variables
                    + e.output_variables
                    + e.observable_variables
                    + e.latent_variables
                    + e.learnable_parameters
                )
                <= variables
            ):
                raise ValueError(f"Undefined variable in {e.equation_id}")
            if not set(e.assumptions) <= assumptions or not set(e.dependencies) <= graph.keys():
                raise ValueError(f"Unresolved dependency in {e.equation_id}")
            if set(e.review_answers) != {f"R{i}" for i in range(1, 13)}:
                raise ValueError("Each equation requires twelve reviewer answers")
            if e.status == "ACCEPTED_FOR_V01" and (
                not e.computable or not e.implementable or not e.code_target or not e.unit_test
            ):
                raise ValueError("Accepted equation lacks implementation trace")
        while graph:
            ready = {k for k, deps in graph.items() if not deps}
            if not ready:
                raise ValueError("Equation dependency cycle")
            graph = {k: deps - ready for k, deps in graph.items() if k not in ready}
        return self


class MethodSpec(Record):
    name: str = "PPCI MethodSpec V0.1"
    version: str = "0.1.0"
    status: Literal[
        "READY_FOR_PROTOTYPE", "REVISION_REQUIRED", "NOVELTY_THREATENED", "NOT_IMPLEMENTABLE"
    ]
    research_status: Literal["UNVALIDATED"] = "UNVALIDATED"
    core_equation_ids: list[str] = Field(min_length=1)
    sections: dict[str, str]
    configuration: dict
    baselines: list[str]
    ablations: list[str]
    metrics: list[str]
    deferred: list[str]
    novelty_threats: list[str]
    mathematical_limitations: list[str]
    implementation_blockers: list[str]
    algorithm_steps: list[str]

    @model_validator(mode="after")
    def sections_complete(self):
        if set(self.sections) != {str(i) for i in range(1, 26)} or any(
            not s.strip() for s in self.sections.values()
        ):
            raise ValueError("MethodSpec requires all 25 nonempty sections")
        return self
