import pytest

from persica import ApplicationBuilder, AsyncComponent, Component, Container, Phase


async def test_phase_orders_ready_components_without_overriding_dependencies():
    events = []

    class Tracked(AsyncComponent, abstract=True):
        async def initialize(self):
            events.append(type(self).__name__)

        async def shutdown(self):
            events.append(f"stop {type(self).__name__}")

    class Repository(Tracked, phase=Phase.REPOSITORY):
        pass

    class Service(Tracked, phase=Phase.SERVICE):
        pass

    class Consumer(Tracked, phase=Phase.DEPENDENCY):
        def __init__(self, service: Service):
            self.service = service

    container = Container()
    container.register(Consumer)
    container.register(Service)
    container.register(Repository)
    app = ApplicationBuilder().container(container).build()
    app.context.run()
    await app.initialize()
    await app.shutdown()
    assert events == ["Repository", "Service", "Consumer", "stop Consumer", "stop Service", "stop Repository"]


def test_phase_and_order_are_mutually_exclusive():
    with pytest.raises(TypeError, match="phase.*order"):

        class InvalidComponent(Component, phase=Phase.SERVICE, order=1):
            pass


def test_phase_requires_an_enum_member():
    with pytest.raises(TypeError, match="Phase"):

        class InvalidComponent(Component, phase="service"):
            pass
