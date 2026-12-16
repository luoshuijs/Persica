import ast
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from typing import TYPE_CHECKING

from networkx import NetworkXError

from persica.scanner.cache import ModuleScan, cache_path, load_cache, save_cache
from persica.scanner.discovery import discover
from persica.scanner.graph import ClassGraph
from persica.scanner.visitor import ClassVisitor
from persica.utils.logging import get_logger

_LOGGER = get_logger(__name__, "ClassPathScanner")

if TYPE_CHECKING:
    from logging import Logger


class ClassPathScanner:
    _logger: "Logger" = _LOGGER

    def __init__(self, default_base_packages: list[str] | None = None, *, cache_dir: str | Path | None = None):
        self.class_graph = ClassGraph()
        self.scanned_modules: list[str] = []
        self._seen: set[str] = set()
        self._cache: dict[str, ModuleScan] = {}
        self._cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._cache_file: Path | None = None
        if default_base_packages is None:
            default_base_packages = []
        self.default_base_packages = default_base_packages

    def flash(self, base_packages: list[str] | None = None):
        """Rebuild the graph from current sources, reusing unchanged class metadata.

        An optional disk cache shares metadata across processes. Imported modules are not reloaded.
        """
        self.class_graph = ClassGraph()
        self.scanned_modules = []
        self._seen.clear()
        roots = list(dict.fromkeys(base_packages or self.default_base_packages))
        previous = None
        if self._cache_dir is not None:
            path = cache_path(self._cache_dir, roots)
            if path != self._cache_file:
                self._cache = load_cache(path)
                self._cache_file = path
            previous = self._cache.copy()
        for base_package in roots:
            self.parse_base_package(base_package)
        self._cache = {name: self._cache[name] for name in self.scanned_modules if name in self._cache}
        if self._cache_file is not None and previous != self._cache:
            save_cache(self._cache_file, self._cache)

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
        try:
            with open(origin, "rb") as file:
                source = file.read()
        except OSError as exc:
            self._logger.debug("Cannot read module %s: %s", module_name, exc)
            return

        self.scanned_modules.append(module_name)
        digest = sha256(source).hexdigest()
        cached = self._cache.get(module_name)
        if cached and cached.origin == origin and cached.is_package == is_package and cached.digest == digest:
            for name, parents in cached.classes:
                self.class_graph.add_class(name, parents, module_name)
            return

        try:
            tree = ast.parse(source.decode("utf-8"), filename=origin)
        except (SyntaxError, UnicodeDecodeError) as exc:
            self._cache.pop(module_name, None)
            self._logger.error("ast parse error", exc_info=exc)
            return

        visitor = ClassVisitor(self.class_graph, module_name, is_package=is_package)
        visitor.visit(tree)
        self._cache[module_name] = ModuleScan(origin, is_package, digest, tuple(visitor.classes))

    def get_modules_to_import(self, superclass_name: str) -> set[str]:
        try:
            return self.class_graph.get_modules_to_import(superclass_name)
        except NetworkXError as exc:
            if "is not in the digraph" in str(exc):
                return set()
            raise RuntimeError("Get Modules Error") from exc
