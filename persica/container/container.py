from __future__ import annotations

import inspect
from itertools import chain
from typing import TYPE_CHECKING, Any, TypeVar, cast, get_args, get_origin

from persica import providers
from persica.components import AsyncComponent, PostProcessor
from persica.container.constructor import constructor_parameters
from persica.container.definition import ObjectDefinition
from persica.container.resolution import ResolutionIndex
from persica.exceptions import AmbiguousDependencyException, CircularDependencyError, NoSuchParameterException
from persica.utils.logging import get_logger

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

T = TypeVar("T")


class Container:
    """Resolve typed dependencies and own the singletons of one application."""

    _logger = get_logger(__name__, "Container")
    _declarations: tuple[providers.Provider, ...] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._declarations = providers.declarations(cls)

    def __init__(self, *, overrides: Mapping[type, object] | None = None):
        self._index: ResolutionIndex | None = None
        self.dependencies: dict[type, set[type]] = {}
        self._creating: dict[type, set[type]] = {}
        self._implicit: set[type] = set()
        self._bindings: dict[type, type] = {}
        self._registered: dict[type, ObjectDefinition] = {}
        self._definitions: dict[type, ObjectDefinition] = {}
        self._instances: dict[type, object] = {}
        self._provided: dict[type, object] = {}
        self._runtime: set[type] = set()
        self._scanned = False

        for declaration in self._declarations:
            declaration.register(self)
        if overrides:
            self._override(overrides)

    def _override(self, overrides: Mapping[type, object]) -> None:
        for cls, value in overrides.items():
            previous = self._bindings.pop(cls, None)
            if previous in self._implicit and previous not in self._bindings.values():
                self._implicit.remove(previous)
                self._registered.pop(previous)
                self._definitions.pop(previous)
            self._implicit.discard(cls)
            self._definitions.pop(cls, None)
            self._registered.pop(cls, None)
            self._provided.pop(cls, None)
            if isinstance(value, (providers.Singleton, providers.Resource, providers.Factory)):
                if not issubclass(value.cls, cls):
                    raise TypeError(f"Override must provide a subtype of {cls.__name__}")
                value.register(self)
                if value.cls is not cls:
                    self.bind(cls, value.cls)
                    self._implicit.add(value.cls)
                continue
            instance = value.instance if isinstance(value, providers.Object) else value
            if instance is None or not isinstance(instance, cls):
                raise TypeError(f"Override must be an instance of {cls.__name__}")
            self._provided[cls] = instance
        self._index = None

    def fork(self, *, overrides: Mapping[type, object] | None = None) -> Container:
        """Copy registrations and borrowed values, excluding application runtime and singleton state."""
        child = Container()
        child._implicit = self._implicit.copy()
        child._registered = self._registered.copy()
        child._definitions = self._definitions.copy()
        child._scanned = self._scanned
        child._bindings = self._bindings.copy()
        child._provided = {cls: obj for cls, obj in self._provided.items() if cls not in self._runtime}
        if overrides:
            child._override(overrides)
        return child

    def request_container(self) -> Container:
        """Borrow assembled singletons and retain factory lifetimes for a request."""
        child = Container()
        child._bindings = self._bindings.copy()
        child._provided = self._provided.copy()
        child._runtime = self._runtime.copy()
        for cls, definition in self._definitions.items():
            if definition.transient:
                child.register(cls, transient=True)
            elif cls in self._instances:
                child._provided[cls] = self._instances[cls]
            else:
                raise RuntimeError("Assemble the application before opening a request scope")
        return child

    def register(self, cls: type, *, transient: bool = False, resource: bool = False) -> None:
        """Register a class for constructor injection, independent of scanning."""
        self._check_available(cls)
        if transient and (resource or issubclass(cls, (PostProcessor, AsyncComponent))):
            raise ValueError("Transient classes cannot have a managed lifecycle or be component processors")
        if resource and not all(
            inspect.iscoroutinefunction(getattr(cls, name, None)) for name in ("initialize", "shutdown")
        ):
            raise TypeError(f"{cls.__name__} must define async initialize() and shutdown()")
        definition = ObjectDefinition(cls, transient, resource)
        self._registered[cls] = self._definitions[cls] = definition
        self._index = None

    def provide(self, instance: object, *, runtime: bool = False) -> None:
        """Borrow an instance from the caller. Runtime values stay out of forks."""
        if instance is None:
            raise TypeError("Cannot provide None as a dependency")
        self._check_available(type(instance))
        self._provided[type(instance)] = instance
        if runtime:
            self._runtime.add(type(instance))
        self._index = None

    def bind(self, interface: type[T], implementation: type[T]) -> None:
        """Select a default without hiding other implementations from collections."""
        self._check_available(interface)
        if interface is implementation or not issubclass(implementation, interface):
            raise TypeError(f"{implementation.__name__} must be a subtype of {interface.__name__}")
        if implementation in self._bindings:
            raise ValueError("A binding must point to a concrete implementation")
        if implementation in self._definitions:
            self._registered[implementation] = self._definitions[implementation]
        elif implementation not in self._provided:
            self.register(implementation)
            self._implicit.add(implementation)
        self._bindings[interface] = implementation

    def _check_available(self, cls: type) -> None:
        if self._creating:
            raise RuntimeError("Cannot change registrations during resolution")
        if cls in self._definitions or cls in self._provided or cls in self._bindings:
            raise ValueError(f"Dependency already registered: {cls.__name__}")

    def _resolution_index(self) -> ResolutionIndex:
        if self._index is None:
            self._index = ResolutionIndex(chain(self._definitions, self._provided))
        return self._index

    def resolve(self, cls: type[T]) -> T:
        """Resolve an exact registration or the only compatible implementation."""
        result = self._resolve_dependency(cls, cls.__name__)
        if result is None:
            raise NoSuchParameterException(f"No dependency registered for {cls.__name__}")
        return cast("T", result)

    def resolve_all(self, cls: type[T]) -> list[T]:
        """Return each compatible registration once, in deterministic order."""
        candidates = self._resolution_index().candidates_for(cls)
        return [cast("T", self._resolve_exact(candidate)) for candidate in candidates]

    def replace_discovered(self, classes: Iterable[type]) -> None:
        """Replace the scan result while retaining explicit declarations and borrowed objects."""
        if self._creating:
            raise RuntimeError("Cannot change registrations during resolution")
        definitions = self._registered.copy()
        for cls in classes:
            if cls not in definitions and cls not in self._provided and cls not in self._bindings:
                definitions[cls] = ObjectDefinition(cls)
        if self._scanned:
            self._instances.clear()
            self.dependencies.clear()
        self._scanned = True
        self._definitions = definitions
        self._index = None

    def instantiate_all(self) -> None:
        """Construct all singletons, including their transitive dependencies."""
        for definition in sorted(self._definitions.values(), key=lambda item: getattr(item.cls, "__order__", 0)):
            if not definition.transient:
                self._resolve_exact(definition.cls)

    def managed_objects(self) -> dict[type, Any]:
        """Return the application-owned resources, excluding borrowed objects."""
        return {
            cls: obj
            for cls, obj in self._instances.items()
            if isinstance(obj, AsyncComponent) or self._definitions[cls].resource
        }

    def _create(self, definition: ObjectDefinition) -> object:
        cls = definition.cls
        if cls in self._creating:
            path = " -> ".join(t.__name__ for t in (*self._creating, cls))
            raise CircularDependencyError(f"Circular dependency: {path}")

        self._creating[cls] = set()
        try:
            processor = self._resolution_index().processor_for(cls)
            obj = cls(**self._build_constructor_params(cls))
            if processor is not None:
                obj = self.resolve(processor).process(obj)
                if not isinstance(obj, cls):
                    raise TypeError(f"{processor.__name__}.process() must return an instance of {cls.__name__}")
            if not definition.transient:
                self._instances[cls] = obj
            self.dependencies[cls] = self._creating[cls]
            return obj
        finally:
            del self._creating[cls]

    def _build_constructor_params(self, cls: type[object]) -> dict[str, Any]:
        try:
            parameters = constructor_parameters(cls)
        except ValueError as exc:
            self._logger.exception("Failed to retrieve __init__ signature for %s", cls.__name__, exc_info=exc)
            raise

        params: dict[str, Any] = {}
        for parameter in parameters:
            name = parameter.name
            annotation = parameter.annotation
            instance = self._resolve_dependency(annotation, name)
            if instance is None:
                if parameter.default != inspect.Parameter.empty:
                    instance = parameter.default
                else:
                    raise NoSuchParameterException(
                        f"Cannot find the {name} parameter of type {getattr(annotation, '__name__', annotation)} required "
                        f"by the {cls.__name__} component"
                    )
            params[name] = instance
        return params

    def _resolve_dependency(self, annotation: Any, parameter_name: str) -> object | None:
        if type(annotation) is not type:
            origin = get_origin(annotation)
            if origin is list:
                args = get_args(annotation)
                if len(args) == 1 and isinstance(args[0], type) and get_origin(args[0]) is None:
                    return self.resolve_all(args[0])
            if origin is not None or not isinstance(annotation, type):
                return None

        exact = self._resolve_exact(annotation)
        if exact is not None:
            return exact

        candidates = self._resolution_index().candidates_for(annotation)
        if len(candidates) > 1:
            raise AmbiguousDependencyException(
                f"Multiple compatible dependencies found for parameter {parameter_name} of type "
                f"{annotation.__name__}: {', '.join(cls.__name__ for cls in candidates)}"
            )
        if not candidates:
            return None
        return self._resolve_exact(candidates[0])

    def _resolve_exact(self, cls: type) -> object | None:
        cls = self._bindings.get(cls, cls)
        if cls in self._provided:
            return self._provided[cls]
        definition = self._definitions.get(cls)
        if definition is None:
            return None
        if self._creating:
            self._creating[next(reversed(self._creating))].add(cls)
        if cls in self._instances:
            return self._instances[cls]
        return self._create(definition)
