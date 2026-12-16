from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Generic, TypeVar, cast, overload

from persica.application.application import Application
from persica.application.context import ApplicationContext
from persica.container import Container
from persica.scanner.path import ClassPathScanner

if TYPE_CHECKING:
    from asyncio import AbstractEventLoop

    from persica.module import Module

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self

AppT = TypeVar("AppT", bound=Application)


class ApplicationBuilder(Generic[AppT]):
    """Compose one application with a fresh or explicitly supplied container."""

    @overload
    def __init__(self: ApplicationBuilder[Application]) -> None: ...

    @overload
    def __init__(self, application_class: type[AppT]) -> None: ...

    def __init__(self, application_class: type[AppT] | None = None) -> None:
        self._application_class = cast("type[AppT]", application_class or Application)
        self._context_class = ApplicationContext
        self._container: Container | None = None
        self._loop: AbstractEventLoop | None = None
        self._modules: list[Module] = []
        self._scanner_packages: list[str] = []
        self._scanner_cache_dir: Path | None = None

    def container(self, container: Container) -> Self:
        self._container = container
        return self

    def install(self, *modules: Module) -> Self:
        """Configure modules in installation order on each build."""
        self._modules.extend(modules)
        return self

    def scan(self, *packages: str) -> Self:
        self._scanner_packages.extend(packages)
        return self

    def set_application_context_class(self, _cls: type[ApplicationContext]) -> Self:
        self._context_class = _cls
        return self

    def set_loop(self, loop: AbstractEventLoop) -> Self:
        self._loop = loop
        return self

    def set_scanner_cache_dir(self, directory: str | Path) -> Self:
        self._scanner_cache_dir = Path(directory)
        return self

    def build(self) -> AppT:
        if not self._scanner_packages and self._container is None and not self._modules:
            raise RuntimeError("No scanner packages specified")

        container = self._container if self._container is not None else Container()
        for module in self._modules:
            module.configure(container)
        scanner = None
        if self._scanner_packages:
            scanner = ClassPathScanner(self._scanner_packages.copy(), cache_dir=self._scanner_cache_dir)
        context = self._context_class(container=container, scanner=scanner)
        return self._application_class(context=context, loop=self._loop)
