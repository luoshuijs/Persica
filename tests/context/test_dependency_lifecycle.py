import pytest

from persica import AsyncComponent, Container, providers
from persica.lifecycle import LifecycleManager


async def test_resource_order_through_an_intermediate_plain_class():
    events = []

    class Database:
        __order__ = 10

        async def initialize(self):
            events.append("open")

        async def shutdown(self):
            events.append("close")

    class Repository:
        def __init__(self, db: Database):
            self.db = db

    class Consumer(AsyncComponent):
        def __init__(self, repo: Repository):
            self.repo = repo

        async def initialize(self):
            events.append("start")

        async def shutdown(self):
            events.append("stop")

    class Services(Container):
        database = providers.Resource(Database)
        repository = providers.Singleton(Repository)
        consumer = providers.Singleton(Consumer)

    container = Services()
    container.instantiate_all()
    lifecycle = LifecycleManager(container)
    await lifecycle.initialize()
    await lifecycle.shutdown()
    assert events == ["open", "start", "stop", "close"]


async def test_collections_wait_for_each_site_and_stop_before_the_sites():
    events = []

    class Site(AsyncComponent):
        async def initialize(self):
            events.append(("start", type(self)))

        async def shutdown(self):
            events.append(("stop", type(self)))

    class First(Site):
        pass

    class Second(Site):
        pass

    class Manager(AsyncComponent):
        def __init__(self, sites: list[Site]):
            self.sites = sites

        async def initialize(self):
            events.append("ready")

        async def shutdown(self):
            events.append("exiting")

    services = Container()
    services.register(Manager)
    services.register(First)
    services.register(Second)
    services.instantiate_all()
    lifecycle = LifecycleManager(services)
    await lifecycle.initialize()
    await lifecycle.shutdown()
    assert set(events[:2]) == {("start", First), ("start", Second)}
    assert events[2:4] == ["ready", "exiting"]
    assert set(events[4:]) == {("stop", First), ("stop", Second)}


async def test_initialization_error_cleans_up_the_attempted_groups_in_reverse():
    events = []

    class Client(AsyncComponent):
        async def initialize(self):
            events.append("connect")

        async def shutdown(self):
            events.append("disconnect")

    class Failing(AsyncComponent):
        def __init__(self, client: Client):
            self.client = client

        async def initialize(self):
            raise RuntimeError("failed to start")

        async def shutdown(self):
            events.append("recover")

    class Consumer(AsyncComponent):
        def __init__(self, service: Failing):
            self.service = service

        async def shutdown(self):
            events.append("unexpected")

    container = Container()
    for cls in (Consumer, Failing, Client):
        container.register(cls)
    container.instantiate_all()
    lifecycle = LifecycleManager(container)
    with pytest.raises(RuntimeError, match="failed to start"):
        await lifecycle.initialize()
    await lifecycle.shutdown()
    assert events == ["connect", "recover", "disconnect"]


def test_invalid_resource_and_transient_lifetime_fail_at_registration():
    class BadResource:
        pass

    with pytest.raises(TypeError, match="BadResource"):
        Container().register(BadResource, resource=True)
    with pytest.raises(ValueError, match="Transient"):
        Container().register(AsyncComponent, transient=True)
