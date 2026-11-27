"""SQLite/local artifacts only; never honor external tracking environment settings."""

import os
from pathlib import Path

from ppci_research.config import load_section
from ppci_research.utils import local_path


def tracking_uri(root):
    settings = load_section("mlflow", root)["tracking"]
    if settings["mode"] != "local_only" or settings["backend"] != "sqlite":
        raise ValueError("Only local SQLite tracking is allowed")
    return "sqlite:///" + local_path(root, settings["database"]).as_posix()


def log_demo(root, artifact):
    os.environ["MLFLOW_ENABLE_TELEMETRY"] = "false"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    os.environ["MLFLOW_ENABLE_ASYNC_LOGGING"] = "false"
    from mlflow import MlflowClient

    root = Path(root).resolve()
    settings = load_section("mlflow", root)["tracking"]
    artifact_root = local_path(root, settings["artifacts"])
    client = MlflowClient(tracking_uri=tracking_uri(root), registry_uri=tracking_uri(root))
    experiment = client.get_experiment_by_name(settings["experiment"])
    if experiment:
        experiment_id = experiment.experiment_id
        if experiment.artifact_location != artifact_root.as_uri():
            raise ValueError("Refusing nonlocal artifact location")
    else:
        experiment_id = client.create_experiment(
            settings["experiment"], artifact_location=artifact_root.as_uri()
        )
    run = client.create_run(
        experiment_id,
        tags={
            "mlflow.runName": "PHASE0_DEMO_RUN",
            "scientific_status": "DEMO_ONLY",
            "provenance": "DEMO / SYNTHETIC / NOT_A_RESEARCH_RESULT",
        },
    )
    try:
        client.log_metric(run.info.run_id, "demo_metric", 1.0)
        client.log_artifact(run.info.run_id, str(artifact))
        client.set_terminated(run.info.run_id)
    except Exception:
        client.set_terminated(run.info.run_id, status="FAILED")
        raise
    verified = client.get_run(run.info.run_id)
    if verified.data.metrics.get("demo_metric") != 1.0 or verified.info.status != "FINISHED":
        raise ValueError("Tracking readback failed")
    return {
        "status": "OK",
        "run_id": run.info.run_id,
        "tracking_uri": tracking_uri(root),
        "tags": verified.data.tags,
    }
