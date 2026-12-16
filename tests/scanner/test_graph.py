import pytest

from persica.scanner.graph import ClassGraph


@pytest.fixture
def graph():
    return ClassGraph()


class TestGraph:
    def test_multiple_roots_with_shared_descendants_and_a_cycle(self, graph: "ClassGraph"):
        graph.add_class("Left", {"Base"}, "left")
        graph.add_class("Right", {"Base"}, "right")
        graph.add_class("Shared", {"Left", "Right", "Leaf"}, "shared")
        graph.add_class("Leaf", {"Shared"}, "leaf")
        graph.add_class("Other", {"Unrelated"}, "other")

        assert graph.get_modules_for_roots({"Left", "Right", "Missing"}) == {"left", "right", "shared", "leaf"}

    def test_add_class(self, graph: "ClassGraph"):
        graph.add_class("Child", {"Parent"}, "module.path")
        assert "Child" in graph.class_to_module
        assert graph.class_to_module["Child"] == "module.path"
        assert graph.find_all_descendants("Parent") == {"Child"}
        assert graph.find_all_ancestors("Parent") == set()

    def test_external_bases_resolve_when_definitions_arrive(self, graph):
        graph.add_class("A", ["External", "Later", "External"], "a")
        graph.add_class("B", ["External"], "b")
        graph.add_class("Later", [], "later")

        assert list(graph.iter_external_bases()) == ["External"]
        assert graph.get_modules_to_import("Later") == {"later", "a"}
        assert graph.find_all_ancestors("A") == {"Later", "External"}

    def test_cycles_exclude_the_query_class(self, graph):
        graph.add_class("A", ["A", "B"], "a")
        graph.add_class("B", ["A"], "b")

        assert graph.find_all_ancestors("A") == {"B"}
        assert graph.find_all_descendants("A") == {"B"}

    def test_missing_class(self, graph):
        assert graph.get_modules_to_import("Missing") == set()
        with pytest.raises(KeyError):
            graph.find_all_ancestors("Missing")
        with pytest.raises(KeyError):
            graph.find_all_descendants("Missing")

    def test_deep_inheritance(self, graph):
        depth = 2000
        for index in range(depth):
            graph.add_class(str(index + 1), [str(index)], "nested")

        assert graph.find_all_descendants("0") == {str(i + 1) for i in range(depth)}

    def test_find_all_ancestors(self, graph: "ClassGraph"):
        graph.add_class("Child", {"Parent"}, "module.path")
        graph.add_class("Parent", {"Grandparent"}, "module.path")
        ancestors = graph.find_all_ancestors("Child")
        assert ancestors == {"Parent", "Grandparent"}

    def test_find_all_descendants(self, graph: "ClassGraph"):
        graph.add_class("Parent", {"Grandparent"}, "module.path")
        graph.add_class("Child", {"Parent"}, "module.path")
        descendants = graph.find_all_descendants("Parent")
        assert descendants == {"Child"}

    def test_get_class_info(self, graph: "ClassGraph"):
        graph.add_class("Child", {"Parent"}, "module.path")
        class_info = graph.get_class_info("Child")
        assert class_info["ancestors"] == {"Parent"}
        assert class_info["descendants"] == set()
        assert class_info["module_path"] == "module.path"

    def test_get_modules_to_import(self, graph: "ClassGraph"):
        graph.add_class("Parent", set(), "module.path.parent")
        graph.add_class("Child", {"Parent"}, "module.path.child")
        modules = graph.get_modules_to_import("Parent")
        assert modules == {"module.path.parent", "module.path.child"}
