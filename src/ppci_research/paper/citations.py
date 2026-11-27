"""Offline integrity checks, not DOI resolution or bibliographic verification."""

import re
from abc import ABC, abstractmethod


class CitationResolver(ABC):
    @abstractmethod
    def verify(self, doi: str) -> dict:
        pass


def validate_citations(bibtex, claim_citations, verified_keys=()):
    entries = re.findall(
        r"@(?!(?:comment|string|preamble)\b)\w+\s*[{(]\s*([^,\s]+)\s*,", bibtex, re.I
    )
    errors, warnings = [], []
    duplicates = sorted({key for key in entries if entries.count(key) > 1})
    errors.extend(f"Duplicate BibTeX key: {key}" for key in duplicates)
    for claim, keys in claim_citations.items():
        if not keys:
            errors.append(f"Claim citation missing: {claim}")
        errors.extend(f"Unknown citation for {claim}: {key}" for key in keys if key not in entries)
    for block in re.split(r"(?=@\w+\s*[{(])", bibtex):
        match = re.match(r"@\w+\s*[{(]\s*([^,\s]+)\s*,", block)
        if not match:
            continue
        key = match.group(1)
        doi = re.search(r'\bdoi\s*=\s*(?:\{([^}]*)\}|"([^"]*)")', block, re.I)
        if not doi or not (doi.group(1) or doi.group(2) or "").strip():
            warnings.append(f"Empty or missing DOI: {key}")
        if key not in verified_keys:
            warnings.append(f"Unverified source: {key}")
    return {"errors": errors, "warnings": warnings, "resolver": "OFFLINE_NOT_RESOLVED"}
