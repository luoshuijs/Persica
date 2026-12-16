from persica import Container


class First:
    pass


class Second:
    pass


class Consumer:
    def __init__(self, service: First):
        self.service = service


def test_constructor_uses_current_container():
    for service in (First(), First()):
        container = Container()
        container.provide(service)
        container.register(Consumer)
        assert container.resolve(Consumer).service is service


def test_required_keyword_only_parameter_and_constructor_locals():
    class KeywordConsumer:
        def __init__(self, first: First, *, second: Second):
            pair = (first, second)
            self.services = pair

    dependencies = (First(), Second())
    container = Container()
    for dependency in dependencies:
        container.provide(dependency)
    container.register(KeywordConsumer, transient=True)
    assert container.resolve(KeywordConsumer).services == dependencies
    assert container.resolve(KeywordConsumer).services == dependencies


def test_string_annotation_follows_rebound_global(monkeypatch):
    class Forward:
        def __init__(self, service: "First"):
            self.service = service

    first, second = First(), Second()
    container = Container()
    container.provide(first)
    container.provide(second)
    container.register(Forward, transient=True)
    assert container.resolve(Forward).service is first
    monkeypatch.setitem(globals(), "First", Second)
    assert container.resolve(Forward).service is second


def test_constructor_changes_between_creations():
    class Mutable:
        def __init__(self, *, service: First = "original"):
            self.service = service

    second = Second()
    container = Container()
    container.provide(second)
    container.register(Mutable, transient=True)
    assert container.resolve(Mutable).service == "original"
    Mutable.__init__.__kwdefaults__["service"] = "changed"
    assert container.resolve(Mutable).service == "changed"
    Mutable.__init__.__annotations__["service"] = Second
    assert container.resolve(Mutable).service is second

    def replacement(self, dependency: Second):
        self.service = dependency

    Mutable.__init__ = replacement
    assert container.resolve(Mutable).service is second
