"""CLI entrypoint for dom-axtree-selector-distiller."""
import argparse
import json
import sys
from typing import Any, Dict, List, Optional

from .core import DomAxTreeDistiller, node_from_dict


def _default_dom() -> Dict[str, Any]:
    return {
        "node_id": "root",
        "tag": "main",
        "children": [
            {"node_id": "banner", "tag": "div", "visible": False, "children": [
                {"node_id": "hidden_btn", "tag": "button", "name": "Promo"}
            ]},
            {"node_id": "form", "tag": "form", "children": [
                {"node_id": "email", "tag": "input", "attributes": {"type": "email", "name": "email", "placeholder": "you@acme.com"}},
                {"node_id": "remember", "tag": "input", "checked": True, "attributes": {"type": "checkbox", "aria-label": "Remember me"}},
                {"node_id": "submit", "tag": "button", "name": "Checkout Now", "attributes": {"data-testid": "checkout-submit"}},
            ]},
        ],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dom-axtree-selector-distiller",
        description="Distill a DOM/AxTree JSON snapshot into compact [eN] interactive selectors.",
    )
    parser.add_argument("--dom-json", default=None, help="Path to DOM/AxTree JSON file")
    parser.add_argument("--max-label-chars", type=int, default=48, help="Maximum label length")
    args = parser.parse_args(argv)

    if args.dom_json:
        with open(args.dom_json, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    else:
        raw = _default_dom()

    root = node_from_dict(raw)
    result = DomAxTreeDistiller(max_label_chars=args.max_label_chars).distill(root)
    print(
        json.dumps(
            {
                "raw_node_count": result.raw_node_count,
                "kept_count": result.kept_count,
                "reduction_ratio": result.reduction_ratio,
                "compact_table": result.compact_table,
                "ref_to_selector": result.ref_to_selector,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
