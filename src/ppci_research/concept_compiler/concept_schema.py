"""Philosophical origin is a source of candidates, never empirical support."""

from typing import Literal

from pydantic import Field, model_validator

from ppci_research.schemas import Provenance

ConceptStatus = Literal[
    "RAW_IDEA",
    "OPERATIONALIZED",
    "FORMALIZED",
    "IMPLEMENTABLE",
    "TESTABLE",
    "VALIDATED",
    "REJECTED",
]


class PPCIConcept(Provenance):
    concept_id: str = Field(pattern=r"^CONCEPT-C\d{2}$")
    name_cn: str
    name_en: str
    philosophical_source: str
    informal_description: str
    ai_interpretation: list[str]
    operational_definition: str | None = None
    observable_variables: list[str] = Field(default_factory=list)
    possible_metrics: list[str] = Field(default_factory=list)
    candidate_computational_mechanisms: list[str] = Field(default_factory=list)
    candidate_operators: list[str] = Field(default_factory=list)
    possible_model_locations: list[str] = Field(default_factory=list)
    possible_training_signals: list[str] = Field(default_factory=list)
    possible_inference_roles: list[str] = Field(default_factory=list)
    falsifiable_hypotheses: list[str] = Field(default_factory=list)
    closest_existing_concepts: list[str] = Field(default_factory=list)
    novelty_status: Literal["UNKNOWN", "THREATENED", "INSUFFICIENT_EVIDENCE"] = (
        "INSUFFICIENT_EVIDENCE"
    )
    evidence_ids: list[str] = Field(default_factory=list)
    status: ConceptStatus = "RAW_IDEA"
    mapping_status: Literal["CANDIDATE_OPERATIONALIZATION"] = "CANDIDATE_OPERATIONALIZATION"

    @model_validator(mode="after")
    def no_shortcut(self):
        if self.status == "VALIDATED":
            raise ValueError(
                "Concept validation is not authorized by infrastructure or synthetic evidence"
            )
        if self.status not in {"RAW_IDEA", "REJECTED"} and not (
            self.operational_definition
            and self.observable_variables
            and self.falsifiable_hypotheses
        ):
            raise ValueError(
                "Operationalized concepts require definitions, variables and hypotheses"
            )
        return self
