from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ObjectDefinition:
    cls: type
    transient: bool = False
    resource: bool = False
