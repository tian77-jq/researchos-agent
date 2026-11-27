"""Legacy signature retained; new lifecycle and publication inputs are mandatory."""


def approved_claim_text(
    claim,
    evidence,
    experiments,
    phase=0,
    *,
    lifecycle=None,
    machine=None,
    citations=None,
    visuals=None,
    registry=None,
):
    if phase == 0 or lifecycle is None or machine is None or registry is None:
        raise ValueError(
            "Paper result export denied: PAPER_ELIGIBLE lifecycle and object graph required"
        )
    from ppci_research.pipelines.core import PublicationPipeline

    return PublicationPipeline().scientific_text(
        machine,
        lifecycle,
        claim,
        evidence,
        experiments,
        citations or [],
        visuals or [],
        registry=registry,
    )
