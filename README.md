# Persica

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Works on my machine](https://img.shields.io/badge/works%20on-my%20machine-brightgreen)
![Status: todo](https://img.shields.io/badge/status-%E5%92%95%E5%92%95%E5%92%95-blue)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

## Introduction

> The name "Persica" is derived from the Latin name of the author's favorite character, known for her distinctive appearance.
>
> "Plum blossoms bloom after the snow, butterflies fly with the spring breeze."

## Design Inspiration
The design inspiration for this framework comes from the [Spring Framework](https://github.com/spring-projects/). 
I am especially impressed by its powerful automatic assembly feature.

## Quick Start
`build()` is synchronous and only constructs the application object. `run()` uses the configured event loop, creating one only when needed, and keeps the application alive until it is stopped. If you pass your own loop, it must not already be running.

```python
from persica import ApplicationBuilder

app = ApplicationBuilder().scan("example_app").build()

# Blocks until the application is stopped, for example with Ctrl+C.
app.run()
```

```python
# example_app/components.py
from persica import AsyncComponent


class HelloComponent(AsyncComponent):
    async def initialize(self):
        print("Persica is running")

    async def shutdown(self):
        print("Persica stopped")
```

## Migrating from 0.1 to 1.0

Version 1.0 removes the old import paths and factory interface. Import public types directly from `persica`.

| 0.1 | 1.0 |
| --- | --- |
| Subclass the builder and set `_application_class` | `ApplicationBuilder(MyApp)` |
| `set_scanner_package()` or `set_scanner_packages()` | `scan("app", "plugins")` |
| `BaseComponent` and `AsyncInitializingComponent` | `Component` and `AsyncComponent` |
| `InterfaceFactory[T].get_object(obj)` | `PostProcessor[T].process(instance)` returns the processed instance |
| `app.factory.get_object(T)` | `app.container.resolve(T)` raises `NoSuchParameterException` if missing |
| Iterate over singleton dictionaries | Inject `list[T]` or call `app.container.resolve_all(T)` |

Custom `Application` constructors receive `context` and `loop` and call `super().__init__(context=context, loop=loop)`. Use providers to create objects and post-processors to customize them after construction.

## Containers and application assembly

Use `ApplicationBuilder(MyApp).scan("example_app").build()` for a custom application. Each application owns one container, available as `app.container`.

```python
from persica import Application, ApplicationBuilder, Component, Container, providers


class Settings:
    pass


class Site(Component, abstract=True):
    pass


class Gallery(Site):
    pass


class SitesManager:
    def __init__(self, sites: list[Site], settings: Settings):
        self.sites = sites
        self.settings = settings


class Services(Container):
    settings = providers.Singleton(Settings)
    manager = providers.Singleton(SitesManager)


class MyApp(Application):
    pass


services = Services()
services.register(Gallery)
app = ApplicationBuilder(MyApp).container(services).build()
manager = services.resolve(SitesManager)
assert manager.sites == [services.resolve(Gallery)]
```

A container also works on its own. Use `register(cls)` for a singleton, `provide(instance)` for an existing object, and `bind(Base, Implementation)` to select a default when several classes match. `resolve_all(Site)` and constructor parameters annotated with `list[Site]` include all matching registrations. An empty set yields an empty list. Mark a common base with `abstract=True` to exclude it from scanning while keeping its concrete subclasses.

To mix declarations and scanning, replace `services.register(Gallery)` with `.scan("example_app")` on the builder and place the site implementations in that package. Resolve consumers after discovery. `app.run()` performs discovery and assembly before initialization. When embedding in an existing loop, use `async with app:` to assemble, initialize and shut down the application. Shut down before rescanning. Rescans rebuild managed singletons and retain explicit registrations and borrowed instances.

| Declaration | Lifetime |
| --- | --- |
| `providers.Singleton(Service)` | One instance per container until rescan |
| `providers.Factory(Request)` | A fresh instance per resolution, without lifecycle hooks |
| `providers.Object(instance)` | The supplied object, shared by containers using this declaration and released by its owner |
| `providers.Resource(Client)` | A singleton with async `initialize()` and `shutdown()` managed by the application |

Explicit declarations take priority over scanned classes of the same type. Duplicate explicit registrations raise an error. Tests can replace a dependency before resolution with `Services(overrides={Settings: Settings()})`. Overrides are borrowed instances local to that container.

Import `Phase` from `persica` and use `class Catalog(AsyncComponent, phase=Phase.SERVICE):` to choose a named priority. Among ready components the phases run in ascending order from `DEPENDENCY` through `REPOSITORY`, `SERVICE`, `COMMAND` and `JOB`. Use either `phase=` or a numeric `order=`. Components without an explicit or inherited priority default to 0.

Dependencies start before their consumers. Among ready components, lower `__order__` values run first and ties start concurrently. Shutdown reverses the attempted groups. Constructor cycles raise `CircularDependencyError` with the dependency path.

## Testing with pytest

Install pytest and pytest-asyncio for these examples. For a unit test, construct `Service(FakeStore())` directly. To exercise dependency injection and cleanup, create a separate container per test. Entering the application runs discovery, assembly and initialization. Exiting shuts down resources even when a test raises.

```python
import pytest
import pytest_asyncio

from persica import ApplicationBuilder, Container, Module, providers


class Store:
    def read(self):
        return "production"


class FakeStore(Store):
    def read(self):
        return "test"


class Service:
    def __init__(self, store: Store):
        self.store = store


class Services(Container):
    store = providers.Singleton(Store)
    service = providers.Singleton(Service)


services = Services()


@pytest_asyncio.fixture
async def app():
    isolated = services.fork(overrides={Store: FakeStore()})
    async with ApplicationBuilder().container(isolated).build() as application:
        yield application


@pytest.mark.asyncio
async def test_service(app):
    assert app.container.resolve(Service).store.read() == "test"
```

`fork()` returns a fresh base container with the registrations, bindings and current discovery results. It leaves behind the scanner, application context and cached singletons. Borrowed values from `provide()` or `providers.Object` remain shared and caller-owned. Override mutable values with fresh instances for isolation. Use `providers.Factory(FakeStore)` to create a new store per resolution. If a production resource is also registered separately or discovered by scanning, override its concrete type directly.

## Modules and request scopes

Reuse the imports and `Store` above. Third-party modules only need a `configure(container)` method. The builder applies installed modules in order at build time. In a web service, put the outer context in the application lifespan and open the inner scope in each request handler.

```python
class StoreModule(Module):
    def configure(self, container: Container):
        container.register(Store)


class Session:
    def __init__(self, store: Store):
        self.store = store
        self.open = False

    async def initialize(self):
        self.open = True

    async def shutdown(self):
        self.open = False


class RequestModule(Module):
    def configure(self, container: Container):
        container.register(Session, resource=True)


@pytest.mark.asyncio
async def test_request():
    async with ApplicationBuilder().install(StoreModule()).build() as app:
        async with app.scope(RequestModule()) as request:
            session = request.resolve(Session)
            assert session.open
            assert session.store is app.container.resolve(Store)
        assert not session.open
```

Requests share application singletons and keep factories transient. Register request resources in the request module and keep them outside application discovery. Each scope closes only its own resources. Finish all requests before shutting down the application.

## Scan cache

Each scanner reuses class and inheritance metadata for unchanged modules. To share this metadata across process restarts, choose a cache directory writable only by the application user.

```python
from pathlib import Path
from persica import ApplicationBuilder

app = (
    ApplicationBuilder()
    .scan("example_app")
    .set_scanner_cache_dir(Path.home() / ".cache" / "example_app" / "persica")
    .build()
)
```

Disk caching is off by default. Each scan reads the source files to verify their content hashes and falls back to parsing when the cache is unavailable. Rescanning does not reload imported Python modules.
