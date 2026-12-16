"""Schedule application-owned resources in concurrent initialization groups."""

import asyncio
from collections import defaultdict
from graphlib import TopologicalSorter
from typing import TYPE_CHECKING, Any

from persica.utils.logging import get_logger

if TYPE_CHECKING:
    from persica.container import Container

_LOGGER = get_logger(__name__, "LifecycleManager")


def _groups(container: "Container") -> list[list[Any]]:
    managed = container.managed_objects()
    ready = defaultdict(list)
    # Traverse plain objects too so a repository can relay a dependency on a resource.
    graph = TopologicalSorter(container.dependencies)
    for cls in managed:
        graph.add(cls)
    graph.prepare()
    groups = []
    while graph.is_active():
        while batch := graph.get_ready():
            for cls in batch:
                if cls in managed:
                    ready[getattr(managed[cls], "__order__", 0)].append(cls)
                else:
                    graph.done(cls)
        if ready:
            current = ready.pop(min(ready))
            groups.append([managed[cls] for cls in current])
            graph.done(*current)
    return groups


class LifecycleManager:
    def __init__(self, container: "Container") -> None:
        self._container = container
        self._started: list[list[Any]] | None = None
        self._closed = False
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def ensure_idle(self) -> None:
        if self._started is not None:
            raise RuntimeError("Shut down the active application before rebuilding it")

    def prepare(self) -> None:
        self.ensure_idle()
        self._closed = False

    async def initialize(self) -> None:
        self.prepare()
        groups = _groups(self._container)
        self._started = []
        for group in groups:
            self._started.append(group)
            tasks = [asyncio.create_task(obj.initialize()) for obj in group]
            try:
                await asyncio.gather(*tasks)
            except BaseException:
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise

        self._active = True

    async def shutdown(self) -> None:
        self._active = False
        if self._closed:
            return
        groups = self._started if self._started is not None else _groups(self._container)
        errors: list[BaseException] = []
        for group in reversed(groups):
            results = await asyncio.gather(*(obj.shutdown() for obj in group), return_exceptions=True)
            for result in results:
                if isinstance(result, BaseException):
                    errors.append(result)
                    _LOGGER.exception("Shutdown failed", exc_info=result)
        self._started = None
        self._closed = True
        if errors:
            raise RuntimeError(f"Application shutdown failed with {len(errors)} error(s)") from errors[-1]
