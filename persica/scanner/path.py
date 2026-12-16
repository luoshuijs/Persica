import ast
from importlib.util import find_spec
from typing import TYPE_CHECKING

from networkx import NetworkXError

from persica.scanner.discovery import discover
from persica.scanner.graph import ClassGraph
from persica.scanner.visitor import ClassVisitor
from persica.utils.logging import get_logger

_LOGGER = get_logger(__name__, "ClassPathScanner")

if TYPE_CHECKING:
    from logging import Logger


class ClassPathScanner:
    _logger: "Logger" = _LOGGER

    def __init__(self, default_base_packages: list[str] | None = None):
        self.class_graph = ClassGraph()
        self.scanned_modules: list[str] = []
        self._seen: set[str] = set()
        if default_base_packages is None:
            default_base_packages = []
        self.default_base_packages = default_base_packages

    def flash(self, base_packages: list[str] | None = None):
        self.class_graph = ClassGraph()
        self.scanned_modules = []
        self._seen.clear()
        for base_package in dict.fromkeys(base_packages or self.default_base_packages):
            self.parse_base_package(base_package)

    def parse_base_package(self, base_package: str):
        if base_package in self._seen:
            return
        package_spec = find_spec(base_package)
        if package_spec is None:
            return

        is_package = package_spec.submodule_search_locations is not None
        if package_spec.origin is not None:
            self._parse_module(base_package, package_spec.origin, is_package=is_package)

        if not is_package:
            return

        for module in discover(package_spec.submodule_search_locations, base_package + "."):
            if module.name not in self._seen:
                self._parse_module(module.name, module.origin, module.is_package)

    def _parse_module(self, module_name: str, origin: str, is_package: bool):
        if origin == "built-in":
            return

        self._seen.add(module_name)
        self._logger.info("Find module: %s", module_name)
        self.scanned_modules.append(module_name)

        try:
            with open(origin, encoding="utf-8") as file:
                source = file.read()
        except (OSError, FileNotFoundError):
            return

        try:
            tree = ast.parse(source, filename=origin)
        except SyntaxError as exc:
            self._logger.error("ast parse error", exc_info=exc)
            return

        visitor = ClassVisitor(self.class_graph, module_name, is_package=is_package)
        visitor.visit(tree)

    def get_modules_to_import(self, superclass_name: str) -> set[str]:
        try:
            return self.class_graph.get_modules_to_import(superclass_name)
        except NetworkXError as exc:
            if "is not in the digraph" in str(exc):
                return set()
            raise RuntimeError("Get Modules Error") from exc
