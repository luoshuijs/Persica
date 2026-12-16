import ast

from persica.scanner.graph import ClassGraph
from persica.scanner.visitor import ClassVisitor

test_visit_simple_class_source_code = """
class A:
    pass
"""


test_visit_inherited_class_source_code = """
class A:
    pass

class B(A):
    pass
"""


test_visit_imported_base_class_source_code = """
from other.module import BaseClass

class Derived(BaseClass):
    pass
"""

test_resolve_full_name_source_code = """
import other.module as om

class Derived(om.BaseClass):
    pass
"""


class TestClassVisitor:
    def test_only_module_bindings_contribute_to_inheritance(self):
        tree = ast.parse("""
from framework import Base

def helper():
    from local import Base
    class Nested(Base): pass

async def other():
    from async_local import Base

class Container:
    from container import Base
    class Inner(Base): pass

if enabled:
    class Component(Base): pass
""")
        graph = ClassGraph()
        ClassVisitor(graph, "example").visit(tree)

        assert graph.get_modules_to_import("framework.Base") == {"example"}
        assert graph.find_all_descendants("framework.Base") == {"example.Component"}
        assert set(graph.class_to_module) == {"example.Container", "example.Component"}

    def test_visit_simple_class(self):
        tree = ast.parse(test_visit_simple_class_source_code)
        graph = ClassGraph()
        visitor = ClassVisitor(graph, "module.test")
        visitor.visit(tree)
        assert graph.class_to_module["module.test.A"] == "module.test"

    def test_visit_inherited_class(self):
        tree = ast.parse(test_visit_inherited_class_source_code)
        graph = ClassGraph()
        visitor = ClassVisitor(graph, "module.test")
        visitor.visit(tree)
        assert graph.find_all_descendants("module.test.A") == {"module.test.B"}

    def test_visit_imported_base_class(self):
        tree = ast.parse(test_visit_imported_base_class_source_code)
        graph = ClassGraph()
        visitor = ClassVisitor(graph, "module.test")
        visitor.visit(tree)
        assert graph.find_all_descendants("other.module.BaseClass") == {"module.test.Derived"}

    def test_resolve_full_name(self):
        tree = ast.parse(test_resolve_full_name_source_code)
        graph = ClassGraph()
        visitor = ClassVisitor(graph, "module.test")
        visitor.visit(tree)
        assert graph.find_all_descendants("other.module.BaseClass") == {"module.test.Derived"}
