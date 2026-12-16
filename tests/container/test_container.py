import pytest

from persica import Container, NoSuchParameterException, providers


class Settings:
    pass


class Service:
    def __init__(self, settings: Settings):
        self.settings = settings


class Request:
    def __init__(self, service: Service):
        self.service = service


class Services(Container):
    settings = providers.Singleton(Settings)
    service = providers.Singleton(Service)
    request = providers.Factory(Request)


def test_standalone_container_has_per_container_singletons_and_per_request_objects():
    container = Services()
    first = container.resolve(Request)
    second = container.resolve(Request)
    assert first is not second
    assert first.service is second.service
    assert first.service.settings is container.resolve(Settings)
    assert Services().resolve(Service) is not first.service


def test_inherited_declaration_can_supply_an_existing_object():
    configured = Settings()

    class Configured(Services):
        settings = providers.Object(configured)

    assert Configured().resolve(Service).settings is configured
    assert Services().resolve(Service).settings is not configured


def test_explicit_registrations_report_conflicts_and_missing_dependencies():
    container = Container()
    with pytest.raises(NoSuchParameterException, match="Service"):
        container.resolve(Service)
    container.register(Service)
    with pytest.raises(NoSuchParameterException, match="settings"):
        container.resolve(Service)
    configured = Settings()
    container.provide(configured)
    assert container.resolve(Service).settings is configured
    with pytest.raises(ValueError, match="Settings"):
        container.register(Settings)
    with pytest.raises(ValueError, match="Service"):
        container.register(Service)
