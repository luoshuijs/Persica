from abc import ABC, abstractmethod

import pytest

from persica import AmbiguousDependencyException, Container, NoSuchParameterException


class Port:
    pass


class Implementation(Port):
    pass


class Alternative(Port):
    pass


class Consumer:
    def __init__(self, dependency: Port):
        self.dependency = dependency


class WithDefault:
    def __init__(self, dependency: Port = "fallback"):
        self.dependency = dependency


def test_unique_compatible_singleton_is_created_and_shared():
    container = Container()
    container.register(Consumer)
    container.register(Implementation)
    assert container.resolve(Consumer).dependency is container.resolve(Implementation)
    assert container.resolve(Port) is container.resolve(Implementation)


def test_external_implementation_is_shared_by_the_consumers():
    external = Implementation()
    container = Container()
    container.provide(external)
    container.register(Consumer)
    assert container.resolve(Consumer).dependency is external
    with pytest.raises(ValueError, match="Implementation"):
        container.register(Implementation)


def test_exact_dependency_takes_priority_over_other_candidates():
    container = Container()
    container.register(Consumer)
    container.register(Implementation)
    container.register(Alternative)
    container.register(Port)
    assert container.resolve(Consumer).dependency is container.resolve(Port)


def test_new_registrations_invalidate_compatible_candidates():
    container = Container()
    container.register(WithDefault, transient=True)
    assert container.resolve(WithDefault).dependency == "fallback"
    container.register(Implementation)
    assert container.resolve(WithDefault).dependency is container.resolve(Implementation)
    container.provide(Alternative())
    with pytest.raises(AmbiguousDependencyException, match="dependency.*Port"):
        container.resolve(WithDefault)
    container.bind(Port, Alternative)
    assert container.resolve(WithDefault).dependency is container.resolve(Alternative)


def test_unannotated_parameter_reports_its_name():
    class Missing:
        def __init__(self, missing_dependency):
            self.value = missing_dependency

    container = Container()
    container.register(Missing)
    with pytest.raises(NoSuchParameterException, match="missing_dependency"):
        container.resolve(Missing)


def test_virtual_subclass_registration_during_batch():
    class Protocol(ABC):
        @abstractmethod
        def connect(self): ...

    class Before:
        def __init__(self, service: Protocol = None):
            self.service = service
            Protocol.register(Implementation)

    class After:
        def __init__(self, service: Protocol):
            self.service = service

    container = Container()
    service = Implementation()
    container.provide(service)
    container.register(Before)
    container.register(After)
    container.instantiate_all()
    assert container.resolve(Before).service is None
    assert container.resolve(After).service is service


def test_registration_inside_a_constructor_fails_without_poisoning_the_container():
    container = Container()

    class Invalid:
        def __init__(self):
            container.register(Port)

    container.register(Invalid)
    with pytest.raises(RuntimeError, match="registrations"):
        container.resolve(Invalid)
    container.register(Port)
    assert isinstance(container.resolve(Port), Port)
