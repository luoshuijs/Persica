DEFAULT_ORDER: int = 0


class Component:
    __order__: int = DEFAULT_ORDER

    def __init_subclass__(cls, *, abstract: bool = False, order: int | None = None, **kwargs):
        super().__init_subclass__(**kwargs)
        cls.__component_abstract__ = abstract
        if order is not None:
            cls.__order__ = order


class AsyncComponent(Component):
    async def initialize(self):
        pass

    async def shutdown(self):
        pass
