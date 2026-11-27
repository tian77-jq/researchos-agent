"""Offline role contracts. No SDK dependency or paid API invocation."""

from abc import ABC, abstractmethod
from typing import Any, Literal

from pydantic import Field

from ppci_research.schemas import Record, ReviewOutput

ROLES = {
    "A01": "Research Director",
    "A02": "Literature Intelligence Agent",
    "A03": "Novelty Auditor",
    "A04": "Theory & Algorithm Agent",
    "A05": "Experiment Scientist",
    "A06": "Reviewer Agent",
    "A07": "Paper Writer",
}


class AgentInput(Record):
    task_id: str = Field(min_length=1)
    role: Literal["A01", "A02", "A03", "A04", "A05", "A06", "A07"]
    context: dict[str, Any] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)


class AgentOutput(Record):
    task_id: str
    role: Literal["A01", "A02", "A03", "A04", "A05", "A06", "A07"]
    status: Literal["MOCK_ONLY", "INSUFFICIENT_EVIDENCE", "BLOCKED"]
    artifact_paths: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)
    review: ReviewOutput | None = None


class BaseResearchAgent(ABC):
    @abstractmethod
    def run(self, request: AgentInput) -> AgentOutput:
        """Return schema-constrained output; never mutate research state."""


class MockResearchAgent(BaseResearchAgent):
    def run(self, request):
        request = AgentInput.model_validate(request.model_dump())
        output = AgentOutput(
            task_id=request.task_id,
            role=request.role,
            status="MOCK_ONLY",
            findings=["DEMO / SYNTHETIC / NOT_A_RESEARCH_RESULT"],
        )
        if request.role in {"A02", "A03", "A06"}:
            output.status = "INSUFFICIENT_EVIDENCE"
        if request.role == "A06":
            output.review = ReviewOutput(
                review_id=f"DEMO-{request.task_id}",
                reviewer_type=request.context.get("persona", "R1 Novelty Reviewer"),
                summary="Adversarial offline review: no verified research evidence supplied.",
                major_concerns=["No verified scientific result"],
                blocking_issues=["Evidence required"],
                required_actions=["Collect and audit evidence"],
                recommendation="INSUFFICIENT_EVIDENCE",
                confidence=1.0,
            )
        if request.role == "A07":
            output.status = "BLOCKED"
            output.findings = ["Phase 0 writing disabled; use Claim Gate in later phases."]
        return output


class AstraResearchAgent(BaseResearchAgent):
    def run(self, request):
        raise NotImplementedError("Paid adapter disabled in Phase 0; no SDK call implemented")


class ResearchDirector:
    """Manager executes a prevalidated DAG with an injected task executor."""

    def execute(self, dag, executor, root):
        return dag.run(executor, root)
