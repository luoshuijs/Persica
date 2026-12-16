import pytest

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
