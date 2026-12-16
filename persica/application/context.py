from typing import TYPE_CHECKING

from persica.container.registry import DefinitionRegistry
from persica.lifecycle import LifecycleManager

if TYPE_CHECKING:
    from persica.container import Container
    from persica.scanner.path import ClassPathScanner


class ApplicationContext:
    def __init__(self, container: "Container", scanner: "ClassPathScanner | None" = None):
        self.container = container
        self.scanner = scanner
        self.lifecycle = LifecycleManager(container)

    def run(self) -> None:
        self.lifecycle.prepare()
        if self.scanner is not None:
            self.scanner.flash()
            DefinitionRegistry(self.container, self.scanner).refresh()
        self.container.instantiate_all()

    async def initialize(self) -> None:
        await self.lifecycle.initialize()

    async def shutdown(self) -> None:
        await self.lifecycle.shutdown()
