from persica.scanner.path import ClassPathScanner


class TestScannerRoots:
    def test_flash_scans_package_root_init_module(self):
        scanner = ClassPathScanner(default_base_packages=["tests.sample_package_init"])

        scanner.flash()

        graph = scanner.class_graph
        assert "tests.sample_package_init" in scanner.scanned_modules
        assert "tests.sample_package_init.PackageRootBase" in graph.graph.nodes
        assert (
            "tests.sample_package_init.PackageRootBase",
            "tests.sample_package_init.PackageRootChild",
        ) in graph.graph.edges

    def test_flash_scans_direct_module_target(self):
        scanner = ClassPathScanner(default_base_packages=["tests.sample_module"])

        scanner.flash()

        graph = scanner.class_graph
        assert scanner.scanned_modules == ["tests.sample_module"]
        assert "tests.sample_module.DirectModuleBase" in graph.graph.nodes
        assert ("tests.sample_module.DirectModuleBase", "tests.sample_module.DirectModuleChild") in graph.graph.edges

    def test_flash_resolves_relative_import_edges(self):
        scanner = ClassPathScanner(default_base_packages=["tests.sample_relative_package"])

        scanner.flash()

        assert "tests.sample_relative_package.base" in scanner.scanned_modules
        assert "tests.sample_relative_package.child" in scanner.scanned_modules
        assert (
            "tests.sample_relative_package.base.RelativeBase",
            "tests.sample_relative_package.child.RelativeChild",
        ) in scanner.class_graph.graph.edges

    def test_flash_scans_namespace_package_root(self, tmp_path, monkeypatch):
        package = tmp_path / "isolated_scan_namespace"
        package.mkdir()
        (package / "child_module.py").write_text(
            "class NamespaceBase: pass\nclass NamespaceChild(NamespaceBase): pass\n", encoding="utf-8"
        )
        monkeypatch.syspath_prepend(str(tmp_path))
        scanner = ClassPathScanner(default_base_packages=["isolated_scan_namespace"])

        scanner.flash()

        assert scanner.scanned_modules == ["isolated_scan_namespace.child_module"]
        assert scanner.class_graph.find_all_descendants("isolated_scan_namespace.child_module.NamespaceBase") == {
            "isolated_scan_namespace.child_module.NamespaceChild"
        }
