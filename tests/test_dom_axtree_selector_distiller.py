"""Unit tests for dom_axtree_selector_distiller."""
import io
import json
import unittest
from contextlib import redirect_stdout

from dom_axtree_selector_distiller import DomAxNode, DomAxTreeDistiller, node_from_dict
from dom_axtree_selector_distiller.cli import main


class TestDomAxTreeSelectorDistiller(unittest.TestCase):
    def test_prunes_invisible_and_ranks_selectors(self) -> None:
        root = node_from_dict({
            "node_id": "r",
            "tag": "div",
            "children": [
                {"node_id": "h", "tag": "div", "visible": False, "children": [
                    {"node_id": "hb", "tag": "button", "name": "Hidden"}
                ]},
                {"node_id": "b1", "tag": "button", "name": "Save", "attributes": {"data-testid": "save-btn", "id": "save1"}},
                {"node_id": "b2", "tag": "button", "name": "Cancel", "attributes": {"id": "cancel-btn"}},
                {"node_id": "l1", "tag": "a", "text": "Docs", "attributes": {"href": "/docs"}},
            ],
        })
        res = DomAxTreeDistiller().distill(root)
        self.assertEqual(res.kept_count, 3)
        self.assertEqual(res.elements[0].ref, "e1")
        self.assertEqual(res.elements[0].primary_selector, '[data-testid="save-btn"]')
        self.assertIn("#save1", res.elements[0].fallback_selectors)
        self.assertEqual(res.elements[1].primary_selector, "#cancel-btn")
        self.assertEqual(res.elements[2].role, "link")
        self.assertIn('[e1] button "Save"', res.compact_table)

    def test_nth_of_type_fallback_for_duplicate_siblings(self) -> None:
        root = DomAxNode(
            node_id="ul",
            tag="ul",
            children=(
                DomAxNode(node_id="i1", tag="button", name="Row 1"),
                DomAxNode(node_id="i2", tag="button", name="Row 2"),
            ),
        )
        res = DomAxTreeDistiller().distill(root)
        self.assertEqual(res.kept_count, 2)
        self.assertIn("button:nth-of-type(2)", res.elements[1].fallback_selectors[-1])

    def test_label_truncation_and_aria_hidden(self) -> None:
        long_text = "A" * 80
        root = DomAxNode(
            node_id="root",
            tag="div",
            children=(
                DomAxNode(node_id="b", tag="button", name=long_text),
                DomAxNode(node_id="ah", tag="button", name="Skip", attributes={"aria-hidden": "true"}),
            ),
        )
        res = DomAxTreeDistiller(max_label_chars=20).distill(root)
        self.assertEqual(res.kept_count, 1)
        self.assertTrue(res.elements[0].label.endswith("..."))
        self.assertEqual(len(res.elements[0].label), 20)

    def test_cli_demo(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["kept_count"], 3)
        self.assertEqual(data["ref_to_selector"]["e3"], '[data-testid="checkout-submit"]')


if __name__ == "__main__":
    unittest.main()
