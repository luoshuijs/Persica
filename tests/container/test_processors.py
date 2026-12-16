import pytest

from persica import AmbiguousDependencyException, Container, PostProcessor


class Product:
    def __init__(self):
        self.label = "original"


class Child(Product):
    pass


class Grandchild(Child):
    pass


class Labeler(PostProcessor[Product]):
    def process(self, instance: Product) -> Product:
        instance.label = "base"
        return instance


class DerivedLabeler(Labeler):
    pass


class ChildLabeler(PostProcessor[Child]):
    def process(self, instance: Child) -> Child:
        instance.label = "child"
        return instance


class NeedsLabeler:
    def __init__(self, processor: Labeler):
        self.processor = processor


def test_inherited_processor_is_itself_injectable_and_shared():
    container = Container()
    container.register(DerivedLabeler)
    container.register(Product)
    container.register(NeedsLabeler)
    assert container.resolve(Product).label == "base"
    assert container.resolve(NeedsLabeler).processor is container.resolve(DerivedLabeler)


def test_exact_processor_wins_and_new_registrations_take_effect():
    container = Container()
    container.register(Child, transient=True)
    container.register(Labeler)
    assert container.resolve(Child).label == "base"
    container.register(ChildLabeler)
    assert container.resolve(Child).label == "child"


@pytest.mark.parametrize("target", [Product, Grandchild])
def test_ambiguous_exact_or_compatible_processors_raise(target):
    container = Container()
    container.register(Labeler)
    container.register(DerivedLabeler if target is Product else ChildLabeler)
    container.register(target)
    with pytest.raises(AmbiguousDependencyException, match=target.__name__):
        container.resolve(target)


def test_replacement_is_the_singleton_injected_into_consumers():
    replacement = Product()

    class Replace(PostProcessor[Product]):
        def process(self, instance: Product) -> Product:
            return replacement

    class Consumer:
        def __init__(self, product: Product):
            self.product = product

    container = Container()
    container.register(Replace)
    container.register(Product)
    container.register(Consumer)
    assert container.resolve(Consumer).product is replacement
    assert container.resolve(Product) is replacement


def test_processor_cannot_replace_a_subclass_with_an_incompatible_base():
    class Invalid(PostProcessor[Product]):
        def process(self, instance: Product) -> Product:
            return Product()

    container = Container()
    container.register(Invalid)
    container.register(Child)
    with pytest.raises(TypeError, match="Child"):
        container.resolve(Child)
