from importlib import import_module
from typing import TYPE_CHECKING

from persica import providers
from persica.components import AsyncComponent, Component, PostProcessor
from persica.container import Container
from persica.exceptions import AmbiguousDependencyException, CircularDependencyError, NoSuchParameterException
from persica.module import Module
from persica.phase import Phase

if TYPE_CHECKING:
    from persica.application import Application, ApplicationBuilder, ApplicationContext

__all__ = [
    "AmbiguousDependencyException",
    "Application",
    "ApplicationBuilder",
    "ApplicationContext",
    "AsyncComponent",
    "CircularDependencyError",
    "Component",
    "Container",
    "Module",
    "Phase",
    "PostProcessor",
    "NoSuchParameterException",
    "providers",
]


def __getattr__(name: str):
    # Standalone containers do not need the scanner.
    if name in {"Application", "ApplicationBuilder", "ApplicationContext"}:
        return getattr(import_module("persica.application"), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
