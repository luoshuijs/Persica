from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from persica.container import Container


class Module(Protocol):
    """Group registrations for an application or one request."""

    def configure(self, container: "Container") -> None: ...
