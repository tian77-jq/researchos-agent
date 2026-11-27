from abc import ABC, abstractmethod

from ppci_research.schemas import DEMO, BenchmarkExample, EvaluationResult

FAMILIES = (
    "math",
    "logic",
    "science",
    "coding",
    "planning",
    "contradiction",
    "counterfactual",
    "ood",
    "efficiency",
)


class Benchmark(ABC):
    @abstractmethod
    def examples(self) -> list[BenchmarkExample]:
        pass

    def evaluate(self, predictions):
        examples = self.examples()
        ids = [p.example_id for p in predictions]
        expected = {e.example_id for e in examples}
        if len(set(ids)) != len(ids) or set(ids) != expected or not examples:
            raise ValueError("Predictions must match examples exactly, without duplicates")
        outputs = {p.example_id: p for p in predictions}
        if any(outputs[e.example_id].scientific_status != e.scientific_status for e in examples):
            raise ValueError("Prediction provenance mismatch")
        return EvaluationResult(
            accuracy=sum(outputs[e.example_id].output == e.reference for e in examples)
            / len(examples),
            count=len(examples),
            scientific_status=examples[0].scientific_status,
            labels=examples[0].labels,
        )


class SyntheticBenchmark(Benchmark):
    def examples(self):
        return [
            BenchmarkExample(example_id=f"DEMO-{i}", input=f"{i}+1", reference=str(i + 1), **DEMO)
            for i in range(3)
        ]
