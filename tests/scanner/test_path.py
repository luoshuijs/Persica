from persica.scanner.path import ClassPathScanner


class TestPathScanner:
    def test_flash_with_test_package(self):
        scanner = ClassPathScanner(default_base_packages=["tests.test_package"])
        scanner.flash()
        graph = scanner.class_graph

        base = "tests.test_package.module_a.BaseClass"
        derived = "tests.test_package.module_a.DerivedClass"
        leaf = "tests.test_package.subpackage.module_b.AnotherDerivedClass"
        assert graph.find_all_ancestors(leaf) == {base, derived}
        assert graph.find_all_descendants(derived) == {leaf}

    def test_get_modules_to_import_existing_class(self):
        scanner = ClassPathScanner(default_base_packages=["tests.test_package"])
        scanner.flash()
        modules = scanner.get_modules_to_import("tests.test_package.module_a.BaseClass")
        expected_modules = {"tests.test_package.module_a", "tests.test_package.subpackage.module_b"}
        assert expected_modules == modules
