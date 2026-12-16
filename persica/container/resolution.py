from abc import ABCMeta, get_cache_token
from typing import TYPE_CHECKING

from persica.components import PostProcessor
from persica.exceptions import AmbiguousDependencyException

if TYPE_CHECKING:
    from collections.abc import Iterable


class ResolutionIndex:
    """Index concrete types until the container's registrations change."""

    def __init__(self, types: "Iterable[type]"):
        self._types = tuple(types)
        self._targets: dict[type, list[type[PostProcessor]]] = {}
        for cls in self._types:
            if issubclass(cls, PostProcessor):
                self._targets.setdefault(cls.target_type(), []).append(cls)
        self._candidates: dict[type, list[type]] | None = None
        self._virtual: dict[type, list[type]] = {}
        self._abc_token = get_cache_token()

    def processor_for(self, cls: type) -> type[PostProcessor] | None:
        if not self._targets:
            return None
        exact = self._targets.get(cls)
        if exact:
            if len(exact) > 1:
                raise AmbiguousDependencyException(f"Multiple processors exactly match {cls.__name__}")
            return exact[0]

        selected = None
        for target, processors in self._targets.items():
            if issubclass(cls, target):
                if selected is not None or len(processors) > 1:
                    raise AmbiguousDependencyException(f"Multiple compatible processors for {cls.__name__}")
                selected = processors[0]
        return selected

    def candidates_for(self, annotation: type) -> list[type]:
        # ABC registration can change compatibility without changing the MRO.
        if type(annotation) is ABCMeta:
            token = get_cache_token()
            if token != self._abc_token:
                self._virtual.clear()
                self._abc_token = token
            if annotation not in self._virtual:
                self._virtual[annotation] = [cls for cls in self._types if issubclass(cls, annotation)]
            return self._virtual[annotation]

        # Arbitrary metaclasses can change their answer on each call.
        if type(annotation) is not type:
            return [cls for cls in self._types if issubclass(cls, annotation)]

        if self._candidates is None:
            self._candidates = {}
            for cls in self._types:
                for base in cls.__mro__:
                    self._candidates.setdefault(base, []).append(cls)
        return self._candidates.get(annotation, [])
