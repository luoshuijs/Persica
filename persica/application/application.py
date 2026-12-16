import asyncio
import platform
import signal
import sys
import threading
from collections.abc import Sequence
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from persica.lifecycle import LifecycleManager
from persica.utils.logging import get_logger

if TYPE_CHECKING:
    from asyncio import AbstractEventLoop
    from collections.abc import AsyncIterator
    from logging import Logger
    from types import TracebackType

    from persica.application.context import ApplicationContext
    from persica.container import Container
    from persica.module import Module

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self

_LOGGER = get_logger(__name__, "Application")


class Application:
    _logger: "Logger" = _LOGGER

    def __init__(self, context: "ApplicationContext", loop: "AbstractEventLoop | None" = None) -> None:
        self.loop = loop
        self._owns_loop = False
        self.context = context
        self.container = context.container
        self.container.provide(context, runtime=True)
        self.container.provide(self, runtime=True)

    async def __aenter__(self) -> Self:
        self.context.lifecycle.ensure_idle()
        try:
            self.context.run()
            await self.initialize()
        except BaseException:
            await self._cleanup_after_error()
            raise
        return self

    async def _cleanup_after_error(self) -> None:
        try:
            await self.shutdown()
        except Exception:
            self._logger.exception("Shutdown failed while handling an application error")

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, traceback: "TracebackType | None"
    ) -> None:
        if exc is None:
            await self.shutdown()
        else:
            await self._cleanup_after_error()

    @asynccontextmanager
    async def scope(self, *modules: "Module") -> "AsyncIterator[Container]":
        """Borrow application singletons and manage request-local registrations."""
        if not self.context.lifecycle.active:
            raise RuntimeError("Request scopes require an initialized application")
        child = self.container.request_container()
        lifecycle = LifecycleManager(child)
        try:
            for module in modules:
                module.configure(child)
            child.instantiate_all()
            await lifecycle.initialize()
            yield child
        except BaseException:
            try:
                await lifecycle.shutdown()
            except Exception:
                self._logger.exception("Request shutdown failed while handling an error")
            raise
        else:
            await lifecycle.shutdown()

    def run(self) -> None:
        self._logger.info("Application Run")
        self._run()

    def _run(self, stop_signals: Sequence[int] | None = None) -> None:  # noqa: PLR0912
        loop = self._get_runtime_loop()
        if loop.is_running():
            raise RuntimeError("Application.run() requires a configured event loop that is not already running")

        primary_error: Exception | None = None
        if platform.system() != "Windows" and threading.current_thread() is threading.main_thread():
            stop_signals = (signal.SIGINT, signal.SIGTERM, signal.SIGABRT)
        if stop_signals is not None:
            for sig in stop_signals or []:
                loop.add_signal_handler(sig, self._raise_system_exit)
        try:
            self.context.run()
            loop.run_until_complete(self.initialize())
            loop.run_forever()
        except (KeyboardInterrupt, SystemExit):
            self._logger.info("Interrupt received! shutting down...")
        except Exception as e:
            primary_error = e
            self._logger.exception("Exception raised:", exc_info=e)
        finally:
            try:
                loop.run_until_complete(self.shutdown())
            except Exception as shutdown_error:
                if primary_error is None:
                    primary_error = shutdown_error
                else:
                    self._logger.exception("Shutdown raised during error handling", exc_info=shutdown_error)
            finally:
                if self._owns_loop:
                    asyncio.set_event_loop(None)
                    loop.close()
                    self.loop = None
                    self._owns_loop = False

        if primary_error is not None:
            raise primary_error.with_traceback(primary_error.__traceback__)

    def _get_runtime_loop(self) -> "AbstractEventLoop":
        if self.loop is not None:
            return self.loop

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._owns_loop = True

        self.loop = loop
        return loop

    @staticmethod
    def _raise_system_exit() -> None:
        raise SystemExit

    async def initialize(self) -> None:
        await self.context.initialize()

    async def shutdown(self) -> None:
        await self.context.shutdown()
