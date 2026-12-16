import asyncio

from persica import AsyncComponent
from tests.shutdown_failure_package import events


class LastShutdownComponent(AsyncComponent, order=30):
    async def shutdown(self):
        events.append("shutdown:last")
        raise RuntimeError("last shutdown failed")


class MiddleShutdownComponent(AsyncComponent, order=20):
    async def shutdown(self):
        events.append("shutdown:middle")


class FirstShutdownComponent(AsyncComponent, order=10):
    async def shutdown(self):
        events.append("shutdown:first")
        raise asyncio.CancelledError("first shutdown cancelled")
