from pathlib import Path

from ppci_research.schemas import ExperimentManifest
from ppci_research.utils import file_hash, local_path


def validate_manifest(manifest, root):
    manifest = ExperimentManifest.model_validate(manifest.model_dump(mode="json"))
    for relative, digest in [
        (manifest.data_path, manifest.data_hash),
        (manifest.code_path, manifest.code_hash),
    ]:
        path = local_path(root, relative)
        if not path.is_file() or file_hash(path) != digest:
            raise ValueError(f"Manifest data/code binding mismatch: {relative}")
    for relative, digest in manifest.artifact_hashes.items():
        path = local_path(root, relative)
        if not path.is_file() or file_hash(path) != digest:
            raise ValueError(f"Missing or modified experiment artifact: {relative}")
    return manifest


def load_manifest(path, root):
    return validate_manifest(
        ExperimentManifest.model_validate_json(Path(path).read_text(encoding="utf-8")), root
    )
