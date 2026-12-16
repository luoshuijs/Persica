from persica import ApplicationBuilder
from persica.scanner.path import ClassPathScanner
from tests.sample_module import ScannedModuleComponent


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


def test_disk_cache_rebuilds_after_source_change_and_corruption(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    directory = tmp_path / "cache"
    source = tmp_path / "persisted.py"
    source.write_text("class Leaf(Left): pass", encoding="utf-8")

    def scan():
        scanner = ClassPathScanner(["persisted"], cache_dir=directory)
        scanner.flash()
        return scanner

    assert scan().get_modules_to_import("persisted.Left") == {"persisted"}
    (cache,) = directory.iterdir()
    assert scan().get_modules_to_import("persisted.Left") == {"persisted"}
    source.write_text("class Leaf(Next): pass", encoding="utf-8")
    updated = scan()
    assert updated.get_modules_to_import("persisted.Left") == set()
    assert updated.get_modules_to_import("persisted.Next") == {"persisted"}
    cache.write_bytes(b"corrupt")
    assert scan().get_modules_to_import("persisted.Next") == {"persisted"}
    assert cache.read_bytes() != b"corrupt"


def test_builder_continues_when_cache_directory_is_a_file(tmp_path):
    path = tmp_path / "blocked"
    path.write_text("keep", encoding="utf-8")
    app = ApplicationBuilder().scan("tests.sample_module").set_scanner_cache_dir(path).build()
    app.context.run()
    assert isinstance(app.container.resolve(ScannedModuleComponent), ScannedModuleComponent)
    assert path.read_text(encoding="utf-8") == "keep"
