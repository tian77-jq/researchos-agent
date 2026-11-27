"""Deterministic DAG scheduler; reviewer iterations create a new DAG."""

from ppci_research.schemas import ResearchTask
from ppci_research.utils import local_path


class TaskDAG:
    def __init__(self, tasks):
        self.tasks = {t.task_id: ResearchTask.model_validate(t.model_dump()) for t in tasks}
        if len(self.tasks) != len(tasks):
            raise ValueError("Duplicate task ID")
        self.topological_order()

    def topological_order(self):
        pending = {key: set(t.dependencies) for key, t in self.tasks.items()}
        if any(not deps.issubset(pending) for deps in pending.values()):
            raise ValueError("Unknown dependency")
        ordered = []
        while pending:
            ready = sorted(key for key, deps in pending.items() if not deps)
            if not ready:
                raise ValueError("Cycle detected")
            for key in ready:
                ordered.append(key)
                del pending[key]
            for deps in pending.values():
                deps.difference_update(ready)
        return ordered

    def transition(self, key, status, root):
        task = self.tasks[key]
        legal = {
            "PENDING": {"READY", "BLOCKED"},
            "READY": {"RUNNING", "BLOCKED"},
            "RUNNING": {"PASSED", "FAILED"},
            "FAILED": set(),
            "PASSED": set(),
            "BLOCKED": set(),
        }
        if status not in legal[task.status]:
            raise ValueError("Illegal task transition")
        if status in {"READY", "RUNNING"} and any(
            self.tasks[d].status != "PASSED" for d in task.dependencies
        ):
            raise ValueError("Dependencies have not passed")
        if status == "PASSED":
            if not all(c.passed for c in task.acceptance_criteria.criteria):
                raise ValueError("Acceptance criteria not satisfied")
            if not task.artifact_paths or any(
                not local_path(root, p).is_file() for p in task.artifact_paths
            ):
                raise ValueError("Missing task artifacts")
        task.status = status

    def run(self, executor, root):
        for key in self.topological_order():
            task = self.tasks[key]
            if any(self.tasks[d].status != "PASSED" for d in task.dependencies):
                self.transition(key, "BLOCKED", root)
                continue
            self.transition(key, "READY", root)
            self.transition(key, "RUNNING", root)
            try:
                executor(task)
                self.transition(key, "PASSED", root)
            except Exception:
                self.transition(key, "FAILED", root)
        return {key: t.status for key, t in self.tasks.items()}
