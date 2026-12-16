import pytest

from persica import (
    AmbiguousDependencyException,
    Application,
    ApplicationBuilder,
    ApplicationContext,
    AsyncComponent,
    CircularDependencyError,
    Container,
    NoSuchParameterException,
    providers,
)
from tests.site_components import FirstSite, SecondSite, Site, SitesManager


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


class CustomApp(Application):
    pass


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


def test_override_is_local_to_one_container_and_can_replace_a_scanned_class():
    class FakeSettings(Settings):
        pass

    class FakeSite(FirstSite):
        pass

    fake = FakeSettings()
    site = FakeSite()
    container = Services(overrides={Settings: fake, FirstSite: site})
    app = ApplicationBuilder().container(container).scan("tests.site_components").build()
    for _ in range(2):
        app.context.run()
        assert app.container.resolve(Service).settings is fake
        assert app.container.resolve(SitesManager).sites == [container.resolve(SecondSite), site]
    assert type(Services().resolve(Settings)) is Settings
    with pytest.raises(TypeError, match="Settings"):
        Services(overrides={Settings: site})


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


def test_single_binding_selects_default_without_limiting_collection():
    container = Container()
    container.register(SecondSite)
    container.register(FirstSite)
    with pytest.raises(AmbiguousDependencyException, match="Site"):
        container.resolve(Site)
    container.bind(Site, FirstSite)
    assert container.resolve(Site) is container.resolve(FirstSite)
    assert container.resolve_all(Site) == [container.resolve(SecondSite), container.resolve(FirstSite)]


def test_empty_collection_is_injected():
    class Consumer:
        def __init__(self, sites: list[Site]):
            self.sites = sites

    container = Container()
    container.register(Consumer)
    assert container.resolve(Consumer).sites == []


def test_circular_dependency_reports_path_and_does_not_poison_later_requests():
    class Parent:
        def __init__(self, children: list[Site]):
            self.children = children

    class Child(Site):
        def __init__(self, parent: Parent):
            self.parent = parent

    container = Container()
    container.register(Parent)
    container.register(Child)
    container.register(Settings)
    with pytest.raises(CircularDependencyError, match="Parent -> Child -> Parent"):
        container.resolve(Parent)
    assert isinstance(container.resolve(Settings), Settings)


def test_custom_application_injects_scanned_components_and_context():
    app = ApplicationBuilder(CustomApp).scan("tests.site_components").build()
    app.context.run()
    assert isinstance(app, CustomApp)
    manager = app.container.resolve(SitesManager)
    assert manager.application is app
    assert [type(site) for site in manager.sites] == [FirstSite, SecondSite]
    assert app.container.resolve(ApplicationContext) is app.context


def test_explicit_instance_wins_over_scan_and_survives_rescanning():
    container = Services()
    external = SecondSite()
    container.provide(external)
    container.bind(Site, FirstSite)
    app = ApplicationBuilder().container(container).scan("tests.site_components").build()
    for _ in range(2):
        app.context.run()
        manager = container.resolve(SitesManager)
        assert manager.sites == [container.resolve(Site), external]
        assert container.resolve(Service).settings is container.resolve(Settings)


def test_container_only_application_and_builder_isolation():
    container = Services()
    service = container.resolve(Service)
    builder = ApplicationBuilder(CustomApp).container(container)
    app = builder.build()
    app.context.run()
    assert app.container.resolve(Service) is service
    assert container.resolve(Application) is app
    with pytest.raises(ValueError, match="ApplicationContext"):
        builder.build()
    default_builder = ApplicationBuilder().scan("tests.site_components")
    first = default_builder.build()
    second = default_builder.scan("tests.sample_module").build()
    first.context.run()
    second.context.run()
    assert first.container.resolve(SitesManager).application is first
    assert second.container.resolve(SitesManager).application is second


async def test_lifecycle_is_managed_once_per_singleton_and_excludes_external_objects():
    events = []

    class Managed(AsyncComponent):
        async def initialize(self):
            events.append(("start", self))

        async def shutdown(self):
            events.append(("stop", self))

    class External(Managed):
        pass

    container = Container()
    container.register(Managed)
    container.provide(External())
    app = ApplicationBuilder().container(container).build()
    app.context.run()
    await app.initialize()
    with pytest.raises(RuntimeError, match="Shut down"):
        app.context.run()
    await app.shutdown()
    await app.shutdown()
    managed = container.resolve(Managed)
    assert events == [("start", managed), ("stop", managed)]
