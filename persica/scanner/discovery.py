import os
from collections.abc import Iterator, Sequence
from importlib.machinery import FileFinder
from importlib.util import find_spec
from pkgutil import get_importer, walk_packages
from typing import NamedTuple


class ModuleSource(NamedTuple):
    name: str
    origin: str
    is_package: bool


def discover(locations: Sequence[str], prefix: str) -> Iterator[ModuleSource]:
    """Discover source packages without importing their initializers."""
    # Let the import system resolve shadowing across multiple namespace locations.
    if len(locations) == 1 and isinstance(get_importer(locations[0]), FileFinder):
        yield from _walk_directory(locations[0], prefix, set())
        return

    for info in walk_packages(locations, prefix=prefix):
        spec = find_spec(info.name)
        if spec is not None and spec.origin is not None:
            yield ModuleSource(info.name, spec.origin, spec.submodule_search_locations is not None)


def _walk_directory(path: str, prefix: str, ancestors: set[str]) -> Iterator[ModuleSource]:
    real_path = os.path.realpath(path)
    if real_path in ancestors:
        return
    try:
        with os.scandir(path) as entries:
            children = sorted(entries, key=lambda entry: entry.name)
    except OSError:
        return

    packages = set()
    for entry in children:
        name = entry.name
        if name == "__pycache__":
            continue
        if "." not in name and entry.is_dir():
            origin = os.path.join(entry.path, "__init__.py")
            if os.path.isfile(origin):
                packages.add(name)
                yield ModuleSource(prefix + name, origin, True)
                yield from _walk_directory(entry.path, prefix + name + ".", ancestors | {real_path})
        elif name.endswith(".py") and entry.is_file():
            stem = name[:-3]
            if stem and stem != "__init__" and "." not in stem and stem not in packages:
                yield ModuleSource(prefix + stem, entry.path, False)
