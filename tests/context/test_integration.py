import asyncio

import pytest

from persica import Application, ApplicationBuilder, Container, Module, NoSuchParameterException, providers


class Store:
    pass


class FakeStore(Store):
    pass


class Service:
    def __init__(self, store: Store):
        self.store = store


class Services(Container):
    store = providers.Singleton(Store)
    service = providers.Singleton(Service)


class Connection:
    def __init__(self, store: Store):
        self.store = store
        self.open = False

    async def initialize(self):
        self.open = True

    async def shutdown(self):
        self.open = False


class Connections(Module):
    def configure(self, container: Container):
        container.register(Connection, resource=True)


class Stores:
    def configure(self, container: Container):
        container.register(Store)


async def test_module_order_and_independent_builds():
    builder = ApplicationBuilder().install(Stores()).install(Connections())
    async with builder.build() as first, builder.build() as second:
        conn = first.container.resolve(Connection)
        assert conn.open
        assert conn.store is first.container.resolve(Store)
        assert conn.store is not second.container.resolve(Store)
        with pytest.raises(RuntimeError, match="active application"):
            async with first:
                pytest.fail("Nested entry succeeded")
        assert conn.open
    assert not conn.open


async def test_failed_entry_preserves_primary_error_and_releases_resources():
    class Broken:
        async def initialize(self):
            raise ValueError("startup")

        async def shutdown(self):
            self.closed = True
            raise RuntimeError("cleanup")

    services = Container()
    services.register(Broken, resource=True)
    with pytest.raises(ValueError, match="startup"):
        async with ApplicationBuilder().container(services).build():
            pytest.fail("Initialization succeeded")
    assert services.resolve(Broken).closed


async def test_fork_of_active_application_rebuilds_services_and_runtime():
    parent = Services()
    original = parent.resolve(Service)
    fake = FakeStore()
    async with ApplicationBuilder().container(parent).install(Connections()).build() as app:
        child = parent.fork(overrides={Store: fake})
        async with ApplicationBuilder().container(child).build() as other:
            assert child.resolve(Application) is other
            assert child.resolve(Service).store is fake
            assert child.resolve(Connection).store is fake
        assert not child.resolve(Connection).open
        assert app.container.resolve(Connection).open
        assert parent.resolve(Service) is original
        assert original.store is not fake


def test_provider_override_and_borrowed_binding():
    parent = Services()
    child = parent.fork(overrides={Store: providers.Factory(FakeStore)})
    assert isinstance(child.resolve(Service).store, FakeStore)
    assert child.resolve(Store) is not child.resolve(Store)
    assert type(parent.resolve(Store)) is Store
    bound = Container()
    bound.bind(Store, FakeStore)
    replacement = Store()
    assert bound.fork(overrides={Store: replacement}).resolve(Store) is replacement
    with pytest.raises(TypeError, match="subtype"):
        parent.fork(overrides={Store: providers.Singleton(Service)})


async def test_concurrent_requests_share_only_app_singletons():
    app = ApplicationBuilder().install(Stores()).build()
    entered = asyncio.Event()
    released = asyncio.Event()

    async def first_request():
        async with app.scope(Connections()) as scope:
            conn = scope.resolve(Connection)
            entered.set()
            await released.wait()
            assert conn.open
            return conn

    async def second_request():
        await entered.wait()
        async with app.scope(Connections()) as scope:
            conn = scope.resolve(Connection)
            assert conn.open
        released.set()
        return conn

    async with app:
        first, second = await asyncio.wait_for(asyncio.gather(first_request(), second_request()), timeout=10)
        assert first is not second
        assert first.store is second.store is app.container.resolve(Store)
        assert not first.open
        assert not second.open
        with pytest.raises(NoSuchParameterException):
            app.container.resolve(Connection)
    with pytest.raises(RuntimeError, match="initialized"):
        async with app.scope():
            pytest.fail("Closed application accepted a request")


async def test_request_failure_releases_only_local_resources():
    class RequestConnection(Connection):
        pass

    class RequestModule:
        def configure(self, container):
            container.register(RequestConnection, resource=True)

    async with ApplicationBuilder().install(Stores(), Connections()).build() as app:
        connections = []

        async def handle():
            async with app.scope(RequestModule()) as scope:
                local = scope.resolve(RequestConnection)
                connections.append(local)
                assert local.open
                raise LookupError

        with pytest.raises(LookupError):
            await handle()
        assert not connections[0].open
        assert app.container.resolve(Connection).open


async def test_replacing_a_binding_skips_implicit_production_constructor():
    class Production(Store):
        def __init__(self):
            pytest.fail("Production store was constructed")

    parent = Container()
    parent.bind(Store, Production)
    child = parent.fork(overrides={Store: providers.Singleton(FakeStore)})
    async with ApplicationBuilder().container(child).build():
        assert child.resolve_all(Store) == [child.resolve(Store)]
