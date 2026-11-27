import tomllib

from ppci_research.utils import local_path, project_root


def load_config(root=None):
    root = root or project_root()
    with local_path(root, "configs/project.toml").open("rb") as stream:
        config = tomllib.load(stream)
    if config["research_policy"] != {
        "phase": 0,
        "offline": True,
        "allow_scientific_results": False,
    }:
        raise ValueError("Phase 0 policy must be fail-closed")
    for relative in config["paths"].values():
        local_path(root, relative)
    return config


def load_section(name, root=None):
    with local_path(root or project_root(), f"configs/{name}.toml").open("rb") as stream:
        return tomllib.load(stream)
