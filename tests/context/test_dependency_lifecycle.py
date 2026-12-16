import pytest

from persica import ApplicationBuilder, AsyncComponent, Container, providers
from tests.site_components import Command, CommandProcessor


@pytest.mark.parametrize("scan", [False, True])
async def test_async_processor_is_ready_before_the_processed_component(scan):
    container = Container()
    builder = ApplicationBuilder().container(container)
    if scan:
        builder.scan("tests.site_components")
    else:
        container.register(Command)
        container.register(CommandProcessor)
    app = builder.build()
    app.context.run()
    await app.initialize()
    try:
        command = container.resolve(Command)
        assert command.processor is container.resolve(CommandProcessor)
        assert command.ready
    finally:
        await app.shutdown()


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

    app = ApplicationBuilder().container(Services()).build()
    app.context.run()
    await app.initialize()
    await app.shutdown()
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
    app = ApplicationBuilder().container(services).build()
    app.context.run()
    await app.initialize()
    await app.shutdown()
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
    app = ApplicationBuilder().container(container).build()
    app.context.run()
    with pytest.raises(RuntimeError, match="failed to start"):
        await app.initialize()
    await app.shutdown()
    assert events == ["connect", "recover", "disconnect"]


def test_invalid_resource_and_transient_lifetime_fail_at_registration():
    class BadResource:
        pass

    with pytest.raises(TypeError, match="BadResource"):
        Container().register(BadResource, resource=True)
    with pytest.raises(ValueError, match="Transient"):
        Container().register(AsyncComponent, transient=True)
