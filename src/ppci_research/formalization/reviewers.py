import importlib


class MathematicalReviewer:
    def review(self, registry):
        issues = []
        for equation in registry.equations:
            if equation.status != "ACCEPTED_FOR_V01":
                continue
            for question, answer in equation.review_answers.items():
                if not answer.strip() or answer.startswith("FAIL"):
                    issues.append(f"{equation.equation_id}:{question}")
            if not equation.differentiable and not equation.training_role:
                issues.append(f"{equation.equation_id}:non-differentiable training undefined")
        return {
            "decision": "REVISE" if issues else "PASS_WITH_LIMITATIONS",
            "issues": issues,
            "scope": "Structural contract checks, not a theorem prover",
        }


class ImplementationReviewer:
    def review(self, registry, root):
        issues = []
        for equation in registry.equations:
            if equation.status != "ACCEPTED_FOR_V01":
                continue
            try:
                module, name = equation.code_target.split(":")
                if not callable(getattr(importlib.import_module(module), name)):
                    raise ValueError("Not callable")
                path, test = equation.unit_test.split("::")
                if f"def {test}(" not in (root / path).read_text(encoding="utf-8"):
                    raise ValueError("Test not found")
            except (ValueError, AttributeError, ImportError, OSError):
                issues.append(equation.equation_id)
        return {
            "decision": "NOT_IMPLEMENTABLE" if issues else "PASS_WITH_LIMITATIONS",
            "issues": issues,
            "scope": "Reference math exists; learned NLI/value/model adapters remain future work",
        }


class NoveltyReviewer:
    def review(self, registry, anchors):
        known = {a["method_id"] for a in anchors}
        missing = sorted(
            {m for e in registry.equations for m in e.inherited_from_methods if m not in known}
        )
        return {
            "decision": "REVISE" if missing else "NOVELTY_THREATENED",
            "issues": missing,
            "threats": [
                "Value-of-computation selection is inherited metareasoning",
                "RISER covers reusable vectors plus RL routing",
                "NLI and verification are inherited",
                "Adaptive stopping predates PPCI",
            ],
            "scope": "Bounded anchor audit; no novelty PASS and no exhaustive priority search",
        }
