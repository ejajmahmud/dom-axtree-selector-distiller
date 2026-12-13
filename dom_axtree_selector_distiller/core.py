"""DOM and Accessibility Tree distillation into compact indexed selector tables."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


INTERACTIVE_ROLES = frozenset({
    "button",
    "link",
    "textbox",
    "searchbox",
    "checkbox",
    "radio",
    "combobox",
    "listbox",
    "option",
    "menuitem",
    "tab",
    "switch",
    "slider",
    "spinbutton",
})

TAG_TO_ROLE: Dict[str, str] = {
    "a": "link",
    "button": "button",
    "select": "combobox",
    "textarea": "textbox",
    "option": "option",
    "summary": "button",
}

INPUT_TYPE_TO_ROLE: Dict[str, str] = {
    "button": "button",
    "submit": "button",
    "reset": "button",
    "checkbox": "checkbox",
    "radio": "radio",
    "range": "slider",
    "search": "searchbox",
}


def _css_escape_attr(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


@dataclass(frozen=True)
class DomAxNode:
    """Normalized node from a browser DOM or accessibility tree snapshot."""

    node_id: str
    tag: str
    role: str = ""
    name: str = ""
    text: str = ""
    visible: bool = True
    disabled: bool = False
    checked: Optional[bool] = None
    attributes: Dict[str, str] = field(default_factory=dict)
    children: Tuple["DomAxNode", ...] = ()


@dataclass(frozen=True)
class DistilledElement:
    """Single actionable UI element with ranked CSS/ARIA selectors."""

    index: int
    ref: str
    role: str
    label: str
    primary_selector: str
    fallback_selectors: Tuple[str, ...]
    attributes_summary: Dict[str, str]
    line: str


@dataclass(frozen=True)
class DistillResult:
    """Compact element table and selector resolution lookup."""

    elements: Tuple[DistilledElement, ...]
    compact_table: str
    raw_node_count: int
    kept_count: int
    reduction_ratio: float
    ref_to_selector: Dict[str, str]


def node_from_dict(data: Dict[str, Any]) -> DomAxNode:
    """Construct a DomAxNode tree recursively from a JSON-compatible dictionary."""
    children = tuple(node_from_dict(c) for c in data.get("children", ()))
    attrs = {str(k): str(v) for k, v in dict(data.get("attributes", {})).items()}
    return DomAxNode(
        node_id=str(data.get("node_id", "")),
        tag=str(data.get("tag", "div")).lower(),
        role=str(data.get("role", "")).lower(),
        name=str(data.get("name", "")),
        text=str(data.get("text", "")),
        visible=bool(data.get("visible", True)),
        disabled=bool(data.get("disabled", False)),
        checked=data.get("checked"),
        attributes=attrs,
        children=children,
    )


class DomAxTreeDistiller:
    """Prunes non-interactive DOM nodes and generates compact [eN] selector tables."""

    def __init__(self, max_label_chars: int = 48) -> None:
        if max_label_chars < 8:
            raise ValueError("max_label_chars must be >= 8.")
        self.max_label_chars = max_label_chars

    def _infer_role(self, node: DomAxNode) -> str:
        if node.role:
            return node.role.lower()
        tag = node.tag.lower()
        if tag == "input":
            itype = node.attributes.get("type", "text").lower()
            return INPUT_TYPE_TO_ROLE.get(itype, "textbox")
        if tag == "a" and "href" in node.attributes:
            return "link"
        return TAG_TO_ROLE.get(tag, "")

    def _is_interactive(self, node: DomAxNode, role: str) -> bool:
        if role in INTERACTIVE_ROLES:
            return True
        if node.tag in ("button", "input", "select", "textarea"):
            return True
        if node.tag == "a" and "href" in node.attributes:
            return True
        if "onclick" in node.attributes or node.attributes.get("tabindex", "") not in ("", "-1"):
            return True
        return False

    def _extract_label(self, node: DomAxNode) -> str:
        candidates = (
            node.name,
            node.attributes.get("aria-label", ""),
            node.text,
            node.attributes.get("placeholder", ""),
            node.attributes.get("title", ""),
            node.attributes.get("value", ""),
        )
        raw = ""
        for c in candidates:
            cleaned = " ".join((c or "").split())
            if cleaned:
                raw = cleaned
                break
        if len(raw) > self.max_label_chars:
            return raw[: self.max_label_chars - 3] + "..."
        return raw

    def _build_selectors(
        self,
        node: DomAxNode,
        role: str,
        label: str,
        css_path: str,
    ) -> Tuple[str, Tuple[str, ...]]:
        candidates: List[str] = []
        attrs = node.attributes
        for test_key in ("data-testid", "data-test", "data-qa"):
            if attrs.get(test_key):
                candidates.append(f'[{test_key}="{_css_escape_attr(attrs[test_key])}"]')
        if attrs.get("id"):
            el_id = attrs["id"]
            if el_id.replace("-", "").replace("_", "").isalnum() and not el_id[0].isdigit():
                candidates.append(f"#{el_id}")
            else:
                candidates.append(f'[id="{_css_escape_attr(el_id)}"]')
        if attrs.get("aria-label"):
            candidates.append(f'{node.tag}[aria-label="{_css_escape_attr(attrs["aria-label"])}"]')
        if attrs.get("name"):
            candidates.append(f'{node.tag}[name="{_css_escape_attr(attrs["name"])}"]')
        if label and role:
            candidates.append(f'role={role}[name="{_css_escape_attr(label)}"]')
        candidates.append(css_path)

        # Deduplicate preserving order
        deduped: List[str] = []
        seen = set()
        for sel in candidates:
            if sel not in seen:
                seen.add(sel)
                deduped.append(sel)
        return deduped[0], tuple(deduped[1:])

    def distill(self, root: DomAxNode) -> DistillResult:
        """Distill a DomAxNode tree into a compact indexed element table."""
        raw_count = 0
        elements: List[DistilledElement] = []

        def walk(node: DomAxNode, path_parts: Tuple[str, ...]) -> None:
            nonlocal raw_count
            raw_count += 1
            if not node.visible or node.attributes.get("aria-hidden", "").lower() == "true":
                return

            role = self._infer_role(node)
            css_path = " > ".join(path_parts) if path_parts else node.tag
            if self._is_interactive(node, role):
                idx = len(elements) + 1
                ref = f"e{idx}"
                label = self._extract_label(node)
                primary, fallbacks = self._build_selectors(node, role or node.tag, label, css_path)

                flags: List[str] = []
                if node.disabled:
                    flags.append("disabled")
                if node.checked is not None:
                    flags.append(f"checked={str(node.checked).lower()}")
                if node.attributes.get("type"):
                    flags.append(f'type={node.attributes["type"]}')

                flag_str = f" ({', '.join(flags)})" if flags else ""
                line = f'[{ref}] {role or node.tag} "{label}"{flag_str} -> {primary}'
                summary_attrs = {
                    k: v
                    for k, v in node.attributes.items()
                    if k in ("id", "name", "type", "href", "data-testid", "aria-label")
                }
                elements.append(
                    DistilledElement(
                        index=idx,
                        ref=ref,
                        role=role or node.tag,
                        label=label,
                        primary_selector=primary,
                        fallback_selectors=fallbacks,
                        attributes_summary=summary_attrs,
                        line=line,
                    )
                )

            # Count sibling tags for deterministic :nth-of-type fallback paths
            tag_counts: Dict[str, int] = {}
            for ch in node.children:
                tag_counts[ch.tag] = tag_counts.get(ch.tag, 0) + 1
            tag_seen: Dict[str, int] = {}
            for ch in node.children:
                tag_seen[ch.tag] = tag_seen.get(ch.tag, 0) + 1
                seg = ch.tag
                if tag_counts[ch.tag] > 1:
                    seg = f"{ch.tag}:nth-of-type({tag_seen[ch.tag]})"
                walk(ch, path_parts + (seg,))

        walk(root, (root.tag,))
        compact_table = "\n".join(el.line for el in elements)
        kept = len(elements)
        reduction = round(1.0 - (kept / raw_count), 4) if raw_count > 0 else 0.0
        ref_map = {el.ref: el.primary_selector for el in elements}
        return DistillResult(
            elements=tuple(elements),
            compact_table=compact_table,
            raw_node_count=raw_count,
            kept_count=kept,
            reduction_ratio=reduction,
            ref_to_selector=ref_map,
        )
