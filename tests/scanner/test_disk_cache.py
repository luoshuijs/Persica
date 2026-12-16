from persica.scanner.path import ClassPathScanner


def test_source_discovery_does_not_execute_unrelated_initializers(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    root = tmp_path / "source_tree"
    child = root / "child"
    child.mkdir(parents=True)
    for directory in (root, child):
        (directory / "__init__.py").write_text("raise RuntimeError('unexpected import')", encoding="utf-8")
    (root / "child.py").write_text("class Shadowed: pass", encoding="utf-8")
    (child / "leaf.py").write_text("from ..base import Base\nclass Leaf(Base): pass", encoding="utf-8")
    scanner = ClassPathScanner(["source_tree"])
    scanner.flash()
    assert scanner.scanned_modules == ["source_tree", "source_tree.child", "source_tree.child.leaf"]
    assert scanner.get_modules_to_import("source_tree.base.Base") == {"source_tree.child.leaf"}
    assert "source_tree.child.Shadowed" not in scanner.class_graph.class_to_module
