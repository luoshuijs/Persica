import os

import pytest

from persica import ApplicationContext, Component, Container
from persica.scanner.path import ClassPathScanner


@pytest.mark.parametrize("child_first", [False, True])
def test_overlapping_roots_visit_each_module_once(child_first):
    parent = "tests.test_package"
    child = "tests.test_package.subpackage"
    roots = [child, parent] if child_first else [parent, child]
    scanner = ClassPathScanner([*roots, parent, f"{child}.module_b"])
    for _ in range(2):
        scanner.flash()
        assert sorted(scanner.scanned_modules) == [parent, f"{parent}.module_a", child, f"{child}.module_b"]
        assert scanner.get_modules_to_import(f"{parent}.module_a.BaseClass") == {
            f"{parent}.module_a",
            f"{child}.module_b",
        }


def test_rescan_detects_equal_size_edit_with_unchanged_timestamp(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    path = tmp_path / "changing_component.py"
    path.write_text("class Leaf(Left): pass", encoding="utf-8")
    scanner = ClassPathScanner(["changing_component"])
    scanner.flash()
    assert scanner.get_modules_to_import("changing_component.Left") == {"changing_component"}

    stat = path.stat()
    path.write_text("class Leaf(Next): pass", encoding="utf-8")
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    scanner.flash()

    assert scanner.get_modules_to_import("changing_component.Left") == set()
    assert scanner.get_modules_to_import("changing_component.Next") == {"changing_component"}


def test_rescan_handles_broken_repaired_deleted_and_new_modules(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    package = tmp_path / "changing_namespace"
    package.mkdir()
    path = package / "leaf.py"
    path.write_text("from .base import Parent\nclass Child(Parent): pass", encoding="utf-8")
    scanner = ClassPathScanner(["changing_namespace"])
    base = "changing_namespace.base.Parent"
    scanner.flash()
    assert scanner.get_modules_to_import(base) == {"changing_namespace.leaf"}

    path.write_text("class Broken(", encoding="utf-8")
    scanner.flash()
    assert scanner.get_modules_to_import(base) == set()

    path.write_text("from .base import Parent\nclass Fixed(Parent): pass", encoding="utf-8")
    scanner.flash()
    assert scanner.class_graph.find_all_descendants(base) == {"changing_namespace.leaf.Fixed"}

    path.rename(package / "moved.py")
    scanner.flash()
    assert scanner.scanned_modules == ["changing_namespace.moved"]
    assert scanner.get_modules_to_import(base) == {"changing_namespace.moved"}


def test_rescan_rebuilds_registry_across_shared_external_bases():
    scanner = ClassPathScanner(["tests.sample_cross_boundary_chain", "tests.sample_cross_boundary_module"])
    container = Container()
    context = ApplicationContext(container, scanner)
    context.run()
    expected = {
        "tests.sample_cross_boundary_chain.module_a",
        "tests.sample_cross_boundary_chain.module_b",
        "tests.sample_cross_boundary_module",
    }
    assert {type(obj).__module__ for obj in container.resolve_all(Component)} == expected

    scanner.default_base_packages = ["tests.sample_cross_boundary_chain"]
    context.run()
    assert {type(obj).__module__ for obj in container.resolve_all(Component)} == expected - {
        "tests.sample_cross_boundary_module"
    }
