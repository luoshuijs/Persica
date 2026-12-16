# Persica

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Works on my machine](https://img.shields.io/badge/works%20on-my%20machine-brightgreen)
![Status: 咕咕咕](https://img.shields.io/badge/status-%E5%92%95%E5%92%95%E5%92%95-blue)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

## 介绍

> Persica 这个名字来源于作者最喜欢的角色的拉丁文名，该角色具有鲜明的外貌特点。
>
> *雪霁梅花开，春来蝴蝶飞*。

## 设计灵感

本框架的设计灵感来源于 [spring-framework](https://github.com/spring-projects/)
特别是对于其强大的自动装配功能受到震撼。

## 从 0.1 迁移到 1.0

1.0 移除了旧版导入路径和工厂接口。应用代码从 `persica` 顶层导入所需类型。

| 0.1 | 1.0 |
| --- | --- |
| 继承 Builder 并设置 `_application_class` | `ApplicationBuilder(MyApp)` |
| `set_scanner_package()`、`set_scanner_packages()` | `scan("app", "plugins")` |
| `BaseComponent`、`AsyncInitializingComponent` | `Component`、`AsyncComponent` |
| `InterfaceFactory[T].get_object(obj)` | `PostProcessor[T].process(instance)`，返回处理后的实例 |
| `app.factory.get_object(T)` | `app.container.resolve(T)`，未找到时抛出 `NoSuchParameterException` |
| 遍历单例字典 | 构造器注入 `list[T]` 或调用 `app.container.resolve_all(T)` |

自定义 `Application` 构造器接收 `context` 和 `loop`，并调用 `super().__init__(context=context, loop=loop)`。对象创建交给 Provider，构造后的处理交给 PostProcessor。

## 容器与应用装配

自定义应用可以直接使用 `ApplicationBuilder(MyApp).scan("example_app").build()`。每个应用通过 `app.container` 访问自己的容器。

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

容器也可以独立使用。用 `register(cls)` 注册单例，用 `provide(instance)` 提供已有实例。当多个实现匹配时，可用 `bind(Base, Implementation)` 指定默认实现。`resolve_all(Site)` 和构造器参数 `list[Site]` 会获取所有匹配的实现，无匹配时返回空列表。公共基类可以用 `abstract=True` 跳过扫描注册，子类仍可被发现。

若要混合使用声明和扫描，可移除 `services.register(Gallery)`，在 Builder 上调用 `.scan("example_app")`，将站点实现放在该包中，等扫描完成后再解析依赖这些站点的对象。`app.run()` 会在初始化前完成扫描和装配。接入已有事件循环时，先调用 `app.context.run()`，再执行 `await app.initialize()`，并在 `finally` 中执行 `await app.shutdown()`。重新扫描前应先关闭应用。重新扫描会重建托管单例，保留显式注册和外部实例。

| 声明 | 生命周期 |
| --- | --- |
| `providers.Singleton(Service)` | 每个容器一个实例，重新扫描时重建 |
| `providers.Factory(Request)` | 每次解析创建新实例，不参与生命周期管理 |
| `providers.Object(instance)` | 使用同一声明的容器共享该实例，由提供者负责释放 |
| `providers.Resource(Client)` | 应用负责调用单例的异步 `initialize()` 和 `shutdown()` |

显式声明优先于同类型的扫描结果，重复显式注册会报错。测试可用 `Services(overrides={Settings: Settings()})` 在首次解析前替换依赖，替换仅影响当前容器，实例由调用方负责释放。

从 `persica` 导入 `Phase` 后，可用 `class Catalog(AsyncComponent, phase=Phase.SERVICE):` 声明优先级。依赖已就绪时，阶段顺序为 `DEPENDENCY`、`REPOSITORY`、`SERVICE`、`COMMAND`、`JOB`。`phase=` 和数字 `order=` 只能选一个。未指定且未继承优先级的组件默认为 0。

应用先启动依赖，再启动使用方。依赖已就绪的组件按 `__order__` 从小到大启动，相同优先级的组件并发初始化，关闭时按已尝试启动的批次逆序执行。构造器循环依赖会引发 `CircularDependencyError` 并附上依赖路径。

## 扫描缓存

同一个扫描器会复用未修改模块的类和继承关系。若要在进程重启后复用这些信息，可指定一个仅由应用用户写入的缓存目录。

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

磁盘缓存默认关闭。每次扫描仍会读取源码并校验内容摘要。缓存不可用时会回退到源码解析。重新扫描不会重新加载已导入的 Python 模块。
