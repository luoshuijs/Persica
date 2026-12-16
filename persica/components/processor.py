from typing import Generic, TypeVar, get_args, get_origin

T = TypeVar("T")


class PostProcessor(Generic[T]):
    """Customize an instance after constructor injection, before its initialization."""

    def process(self, instance: T) -> T:
        raise NotImplementedError

    @classmethod
    def target_type(cls) -> type[T]:
        for parent in cls.__mro__:
            for base in vars(parent).get("__orig_bases__", ()):
                origin = get_origin(base)
                if isinstance(origin, type) and issubclass(origin, PostProcessor):
                    args = get_args(base)
                    if len(args) == 1 and isinstance(args[0], type):
                        return args[0]
        raise TypeError(f"{cls.__name__} must specify a concrete PostProcessor target")
