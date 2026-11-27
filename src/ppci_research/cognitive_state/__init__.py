"""Unvalidated architectural interfaces, not an implemented PPCI controller.

State = (g, z, H, E, m, W, B, Omega). Conflict is an optional demand signal.
Scores have estimator-specific scales; neither their comparability nor utility is
established. No detector, policy, transition, value theory, or tool is implemented.
"""

from enum import StrEnum
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

Nonempty = Annotated[str, Field(min_length=1, strict=True)]
Count = Annotated[int, Field(ge=0, strict=True)]
Finite = Annotated[float, Field(allow_inf_nan=False, strict=True)]


class InterfaceModel(BaseModel):
    """Frozen, extra-field rejecting records with immutable nested containers."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


class Provenance(InterfaceModel):
    source_id: Nonempty
    locator: Nonempty
    method: Nonempty


class SignalKind(StrEnum):
    CONFLICT = "CONFLICT"
    UNCERTAINTY = "UNCERTAINTY"
    INFORMATION = "INFORMATION"
    DIVERGENCE = "DIVERGENCE"
    CONVERGENCE = "CONVERGENCE"
    CAUSAL_ESSENCE = "CAUSAL_ESSENCE"
    TEMPORAL_DEVELOPMENT = "TEMPORAL_DEVELOPMENT"
    VERIFICATION = "VERIFICATION"
    SYNTHESIS = "SYNTHESIS"
    GOAL_REFORMULATION = "GOAL_REFORMULATION"
    QUESTION = "QUESTION"
    RESOURCE_PRESSURE = "RESOURCE_PRESSURE"


class DemandSignal(InterfaceModel):
    kind: SignalKind
    measurement_status: Literal["UNKNOWN", "ESTIMATED"] = "UNKNOWN"
    value: Finite | None = None
    scale: Nonempty
    unit: Nonempty
    scope: Nonempty
    limitations: Annotated[tuple[Nonempty, ...], Field(min_length=1)]
    provenance: Provenance
    scientific_status: Literal["UNVALIDATED"] = "UNVALIDATED"

    @model_validator(mode="after")
    def validate_measurement(self):
        if (self.measurement_status == "UNKNOWN") != (self.value is None):
            raise ValueError("UNKNOWN requires no value; ESTIMATED requires a finite value")
        return self


class CognitiveDemandState(InterfaceModel):
    signals: tuple[DemandSignal, ...] = ()
    scientific_status: Literal["UNVALIDATED"] = "UNVALIDATED"

    @model_validator(mode="after")
    def unique_signal_kinds(self):
        kinds = [signal.kind for signal in self.signals]
        if len(kinds) != len(set(kinds)):
            raise ValueError("Each signal kind may occur once per demand state")
        return self

    def get(self, kind: SignalKind) -> DemandSignal | None:
        """An absent signal is unassessed, never an implicit zero."""
        return next((signal for signal in self.signals if signal.kind == kind), None)


class CognitiveOperator(StrEnum):
    DIVERGE = "DIVERGE"
    CONVERGE = "CONVERGE"
    CONTRAST = "CONTRAST"
    DECOMPOSE = "DECOMPOSE"
    ESSENCE = "ESSENCE"
    DEVELOP = "DEVELOP"
    REVERSE = "REVERSE"
    COUNTERFACTUAL = "COUNTERFACTUAL"
    ANALOGIZE = "ANALOGIZE"
    CROSS_DOMAIN_TRANSFER = "CROSS_DOMAIN_TRANSFER"
    EVIDENCE_CHECK = "EVIDENCE_CHECK"
    VERIFY = "VERIFY"
    SYNTHESIZE = "SYNTHESIZE"
    REFORMULATE = "REFORMULATE"
    QUESTION = "QUESTION"
    RETRIEVE = "RETRIEVE"
    REFLECT = "REFLECT"
    HALT = "HALT"


class StateItem(InterfaceModel):
    """A declared representation with provenance; content is not certified true."""

    item_id: Nonempty
    content: Nonempty
    provenance: Provenance


class ValueConstraint(InterfaceModel):
    constraint_id: Nonempty
    stakeholder: Nonempty
    requirement: Nonempty
    assessment: Literal["UNKNOWN", "SATISFIED", "VIOLATED"] = "UNKNOWN"
    assessment_evidence: tuple[StateItem, ...] = ()

    @model_validator(mode="after")
    def require_assessment_evidence(self):
        if self.assessment != "UNKNOWN" and not self.assessment_evidence:
            raise ValueError("A declared value assessment requires supporting evidence")
        return self


class ValueWorldModelPlane(InterfaceModel):
    """Cross-cutting context, not a fourth operator or a measured utility scalar."""

    world_state: tuple[StateItem, ...] = ()
    belief_state: tuple[StateItem, ...] = ()
    institutional_context: tuple[StateItem, ...] = ()
    stakeholder_impacts: tuple[StateItem, ...] = ()
    value_constraints: tuple[ValueConstraint, ...] = ()
    scientific_status: Literal["UNVALIDATED"] = "UNVALIDATED"


class ComputeBudget(InterfaceModel):
    """Token accounting only; no conversion to FLOPs, latency or money is implied."""

    remaining_tokens: Count
    remaining_external_calls: Count = 0


class CognitiveTarget(InterfaceModel):
    kind: Literal["GOAL", "STATE", "HYPOTHESIS", "EVIDENCE", "QUESTION", "MEMORY"]
    item_id: Nonempty


class ExternalAction(InterfaceModel):
    """Request passed to an external agent; this record performs no action."""

    request_id: Nonempty
    kind: Literal["ASK", "RETRIEVE", "OBSERVE", "ACT"]
    description: Nonempty


class CognitiveAction(InterfaceModel):
    target: CognitiveTarget | None
    operator: CognitiveOperator
    budget: Count
    depth: Count
    external_action: ExternalAction | None = None
    halt_reason: Literal["SUCCESS", "BUDGET_EXHAUSTED", "INFEASIBLE", "INSUFFICIENT_EVIDENCE"] | None = None
    scientific_status: Literal["UNVALIDATED"] = "UNVALIDATED"

    @model_validator(mode="after")
    def validate_halt(self):
        if self.operator == CognitiveOperator.HALT:
            if self.halt_reason is None:
                raise ValueError("HALT requires a declared reason; stopping does not certify correctness")
            if self.budget != 0 or self.depth != 0 or self.external_action is not None:
                raise ValueError("HALT cannot allocate tokens, depth, or external action")
        else:
            if self.target is None:
                raise ValueError("A non-HALT action requires an explicit target")
            if self.halt_reason is not None:
                raise ValueError("Only HALT may declare a halt reason")
        return self


class ExternalObservation(InterfaceModel):
    request_id: Nonempty
    outcome: Literal["SUCCESS", "FAILURE"]
    content: Nonempty
    provenance: Provenance


class GeneralCognitiveState(InterfaceModel):
    g: StateItem
    z: tuple[StateItem, ...] = ()
    H: tuple[StateItem, ...] = ()
    E: tuple[StateItem, ...] = ()
    m: tuple[StateItem, ...] = ()
    W: ValueWorldModelPlane = Field(default_factory=ValueWorldModelPlane)
    B: ComputeBudget
    Omega: CognitiveDemandState = Field(default_factory=CognitiveDemandState)
    scientific_status: Literal["UNVALIDATED"] = "UNVALIDATED"


def validate_action_budget(state: GeneralCognitiveState, action: CognitiveAction) -> None:
    """Check declared ceilings only; no accounting update or authorization is granted."""
    if action.budget > state.B.remaining_tokens:
        raise ValueError("Action exceeds remaining token budget")
    if action.external_action is not None and state.B.remaining_external_calls < 1:
        raise ValueError("No external-call budget remains")


def validate_observation(action: CognitiveAction, observation: ExternalObservation) -> None:
    """Reject observations that cannot be linked to this external request."""
    if action.external_action is None:
        raise ValueError("Action has no external request")
    if observation.request_id != action.external_action.request_id:
        raise ValueError("Observation request_id does not match action")


class CognitivePolicy(Protocol):
    def propose(self, state: GeneralCognitiveState) -> CognitiveAction:
        """Candidate pi(a | S) interface; implementations must be separately audited."""
        ...


class CognitiveTransition(Protocol):
    def update(
        self,
        state: GeneralCognitiveState,
        action: CognitiveAction,
        observation: ExternalObservation | None,
    ) -> GeneralCognitiveState:
        """Candidate F(S, a, o) interface; no transition semantics are claimed."""
        ...
