import inspect
from importlib import import_module
from typing import TYPE_CHECKING

from persica.components import Component, PostProcessor
from persica.utils.logging import get_logger

if TYPE_CHECKING:
    from persica.container import Container
    from persica.scanner.path import ClassPathScanner

_LOGGER = get_logger(__name__, "DefinitionRegistry")


class DefinitionRegistry:
    """Import only modules reachable from a component or processor base."""

    def __init__(self, container: "Container", scanner: "ClassPathScanner"):
        self.container = container
        self.scanner = scanner

    def refresh(self) -> None:
        discovered = []
        for name in sorted(self._get_framework_modules()):
            try:
                module = import_module(name)
            except Exception:
                _LOGGER.exception("Could not import %s", name)
                raise
            for _, cls in inspect.getmembers(module, inspect.isclass):
                if cls.__module__ != name or inspect.isabstract(cls) or vars(cls).get("__component_abstract__"):
                    continue
                if issubclass(cls, (Component, PostProcessor)):
                    discovered.append(cls)
        self.container.replace_discovered(discovered)

    def _get_framework_modules(self) -> set[str]:
        roots = {"persica.Component", "persica.AsyncComponent", "persica.PostProcessor"}
        graph = self.scanner.class_graph
        for parent in graph.graph:
            if parent in roots or parent in graph.class_to_module:
                continue
            parent_class = self._resolve_runtime_class(parent)
            if parent_class is not None and issubclass(parent_class, (Component, PostProcessor)):
                roots.add(parent)
        modules: set[str] = set()
        for root in roots:
            modules.update(self.scanner.get_modules_to_import(root))
        return modules.intersection(self.scanner.scanned_modules)

    def _resolve_runtime_class(self, class_name: str) -> type[object] | None:
        module_name, _, attribute_name = class_name.rpartition(".")
        if not module_name or not attribute_name:
            return None
        try:
            module = import_module(module_name)
        except Exception:
            return None
        candidate = getattr(module, attribute_name, None)
        if isinstance(candidate, type):
            return candidate
        return None
