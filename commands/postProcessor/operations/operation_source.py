from dataclasses import dataclass
from typing import Any


# Fusion strategies of Probe WCS and Probe Geometry operations
PROBE_STRATEGIES = ("probe", "probe_geometry")


@dataclass(frozen=True)
class OperationSource:
    raw: Any
    name: str
    isSuppressed: bool
    hasToolpath: bool
    tool: Any | None
    toolNumber: int | None
    isProbe: bool = False


def raw_operation(source: Any) -> Any:
    return source.raw if isinstance(source, OperationSource) else source
