from persica.phase import Phase

DEFAULT_ORDER: int = 0


class Component:
    __order__: int = DEFAULT_ORDER
    __phase__: Phase | None = None

    def __init_subclass__(
        cls, *, abstract: bool = False, order: int | None = None, phase: Phase | None = None, **kwargs
    ):
        super().__init_subclass__(**kwargs)
        cls.__component_abstract__ = abstract

        if phase is not None and order is not None:
            raise TypeError("Component subclasses cannot define both phase and order")

        if phase is not None and not isinstance(phase, Phase):
            raise TypeError("Component phase must be a Phase enum value")

        if order is not None:
            cls.__order__ = order
            cls.__phase__ = None
        elif phase is not None:
            cls.__order__ = int(phase)
            cls.__phase__ = phase


class AsyncComponent(Component):
    async def initialize(self):
        pass

    async def shutdown(self):
        pass
