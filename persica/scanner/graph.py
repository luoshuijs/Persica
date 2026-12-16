from collections.abc import Iterable, Iterator


class ClassGraph:
    """Track inheritance for component discovery across module boundaries."""

    def __init__(self):
        self._children: dict[str, set[str]] = {}
        self._parents: dict[str, set[str]] = {}
        self.class_to_module: dict[str, str] = {}

    def add_class(self, class_name: str, parent_names: Iterable[str], module_path: str) -> None:
        self.class_to_module[class_name] = module_path
        self._children.setdefault(class_name, set())
        parents = self._parents.setdefault(class_name, set())
        for parent in parent_names:
            self._children.setdefault(parent, set()).add(class_name)
            self._parents.setdefault(parent, set())
            parents.add(parent)

    def iter_external_bases(self) -> Iterator[str]:
        """Yield each referenced base without a scanned definition once."""
        for name in self._children:
            if name not in self.class_to_module:
                yield name

    @staticmethod
    def _reachable(roots: set[str], adjacency: dict[str, set[str]]) -> set[str]:
        seen = roots.copy()
        pending = list(seen)
        while pending:
            for neighbor in adjacency[pending.pop()]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    pending.append(neighbor)
        return seen

    def find_all_ancestors(self, class_name: str) -> set[str]:
        """Return strict ancestors, raising KeyError for an unknown class."""
        return self._reachable({class_name}, self._parents) - {class_name}

    def find_all_descendants(self, class_name: str) -> set[str]:
        """Return strict descendants, raising KeyError for an unknown class."""
        return self._reachable({class_name}, self._children) - {class_name}

    def get_class_info(self, class_name: str) -> dict[str, object]:
        return {
            "ancestors": self.find_all_ancestors(class_name),
            "descendants": self.find_all_descendants(class_name),
            "module_path": self.class_to_module.get(class_name),
        }

    def get_modules_to_import(self, class_name: str) -> set[str]:
        return self.get_modules_for_roots({class_name})

    def get_modules_for_roots(self, roots: set[str]) -> set[str]:
        """Visit each reachable class once, even with shared descendants."""
        known_roots = {root for root in roots if root in self._children}
        seen = self._reachable(known_roots, self._children)
        return {self.class_to_module[cls] for cls in seen if cls in self.class_to_module}
