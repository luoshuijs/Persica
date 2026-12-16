"""Immutable declarations shared by container classes. Instances live in each container."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from persica.container import Container


@dataclass(frozen=True)
class Singleton:
    cls: type

    def register(self, container: "Container") -> None:
        container.register(self.cls)


@dataclass(frozen=True)
class Factory:
    cls: type

    def register(self, container: "Container") -> None:
        container.register(self.cls, transient=True)


@dataclass(frozen=True)
class Resource:
    """A singleton with async initialize() and shutdown() methods."""

    cls: type

    def register(self, container: "Container") -> None:
        container.register(self.cls, resource=True)


@dataclass(frozen=True)
class Object:
    instance: object

    def register(self, container: "Container") -> None:
        container.provide(self.instance)


Provider = Singleton | Factory | Resource | Object


def declarations(cls: type) -> tuple[Provider, ...]:
    attributes = {}
    for parent in reversed(cls.__mro__):
        attributes.update(vars(parent))
    return tuple(value for value in attributes.values() if isinstance(value, Provider))
