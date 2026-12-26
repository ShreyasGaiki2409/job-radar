"""The one record type that every source produces."""
from dataclasses import dataclass, field


@dataclass
class Job:
    source: str
    company: str
    title: str
    url: str
    location: str = ""
    description: str = ""
    score: int = 0
    flags: list = field(default_factory=list)
