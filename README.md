<h1 style="text-align: center;">Persica</h1>

<div style="text-align: center;">
<img src="https://img.shields.io/badge/python-3.10%2B-blue" alt="">
<img src="https://img.shields.io/badge/works%20on-my%20machine-brightgreen" alt="">
<img src="https://img.shields.io/badge/status-%E5%92%95%E5%92%95%E5%92%95-blue" alt="">
<a href="https://black.readthedocs.io/en/stable/index.html"><img src="https://img.shields.io/badge/code%20style-black-000000.svg" alt="code_style" /></a>
</div>

# Introduction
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

## Migrating to the container API

The old import paths and factory interface have been removed. Import public types directly from `persica`.

| Previous API | Container API |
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

To mix declarations and scanning, replace `services.register(Gallery)` with `.scan("example_app")` on the builder and place the site implementations in that package. Resolve consumers after discovery. `app.run()` performs discovery and assembly before initialization. When embedding in an existing loop, call `app.context.run()` first, then `await app.initialize()` and `await app.shutdown()` in a `finally` block. Shut down before rescanning. Rescans rebuild managed singletons and retain explicit registrations and borrowed instances.

| Declaration | Lifetime |
| --- | --- |
| `providers.Singleton(Service)` | One instance per container until rescan |
| `providers.Factory(Request)` | A fresh instance per resolution, without lifecycle hooks |
| `providers.Object(instance)` | The supplied object, shared by containers using this declaration and released by its owner |
| `providers.Resource(Client)` | A singleton with async `initialize()` and `shutdown()` managed by the application |

Explicit declarations take priority over scanned classes of the same type. Duplicate explicit registrations raise an error. Tests can replace a dependency before resolution with `Services(overrides={Settings: Settings()})`. Overrides are borrowed instances local to that container.

Dependencies start before their consumers. Among ready components, lower `__order__` values run first and ties start concurrently. Shutdown reverses the attempted groups. Constructor cycles raise `CircularDependencyError` with the dependency path.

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
