from dataclasses import dataclass, field


def format_citation(metadata: dict) -> str:
    """Citation lisible d'un chunk : [fichier.pdf, p.3] ou [fichier.pdf, p.3-4]."""
    start, end = metadata["page_start"], metadata["page_end"]
    pages = f"p.{start}" if start == end else f"p.{start}-{end}"
    return f"[{metadata['source']}, {pages}]"


@dataclass
class Chunk:
    """Un morceau de cours prêt à être indexé."""

    text: str
    metadata: dict = field(default_factory=dict)

    @property
    def citation(self) -> str:
        return format_citation(self.metadata)
