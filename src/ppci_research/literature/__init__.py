from abc import ABC, abstractmethod

from pydantic import Field

from ppci_research.schemas import DEMO, PaperRecord, Record


class SearchQuery(Record):
    text: str = Field(min_length=1)
    limit: int = Field(default=10, ge=1, le=100)


class SearchResult(Record):
    provider: str
    query: SearchQuery
    papers: list[PaperRecord]


class LiteratureProvider(ABC):
    @abstractmethod
    def search(self, query: SearchQuery) -> SearchResult:
        pass


class PaperResolver(ABC):
    @abstractmethod
    def resolve(self, identifier: str) -> PaperRecord | None:
        pass


class CitationGraphProvider(ABC):
    @abstractmethod
    def citations(self, paper_id: str) -> list[str]:
        pass


class MockLiteratureProvider(LiteratureProvider, PaperResolver, CitationGraphProvider):
    def __init__(self):
        self.paper = PaperRecord(
            paper_id="DEMO-PAPER-001",
            title="SYNTHETIC fixture, not a publication",
            source_type="SYNTHETIC",
            **DEMO,
        )

    def search(self, query):
        return SearchResult(
            provider="MOCK_ONLY", query=query, papers=[self.paper.model_copy(deep=True)]
        )

    def resolve(self, identifier):
        return self.paper.model_copy(deep=True) if identifier == self.paper.paper_id else None

    def citations(self, paper_id):
        return []
