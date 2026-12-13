"""DOM AxTree Selector Distiller: compact [eN] element tables & stable fallback selectors."""
from .core import (
    DistilledElement,
    DistillResult,
    DomAxNode,
    DomAxTreeDistiller,
    node_from_dict,
)

__version__ = "0.1.0"
__all__ = [
    "DistilledElement",
    "DistillResult",
    "DomAxNode",
    "DomAxTreeDistiller",
    "node_from_dict",
]
