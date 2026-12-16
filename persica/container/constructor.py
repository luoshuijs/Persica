import inspect
from types import CodeType, FunctionType
from typing import Any, NamedTuple
from weakref import WeakKeyDictionary


class _Parameter(NamedTuple):
    name: str
    annotation: Any
    default: Any


class _Plan(NamedTuple):
    code: CodeType
    defaults: tuple | None
    keywords: dict
    annotations: dict
    bindings: dict
    parameters: tuple[_Parameter, ...]

    def matches(self, init: FunctionType) -> bool:
        return (
            self.code is init.__code__
            and self.defaults is init.__defaults__
            and _same_values(self.keywords, init.__kwdefaults__ or {})
            and _same_values(self.annotations, init.__annotations__)
            and _same_values(self.bindings, init.__globals__, subset=True)
        )


def _same_values(snapshot: dict, current: dict, *, subset: bool = False) -> bool:
    if not subset and len(snapshot) != len(current):
        return False
    return not snapshot or all(key in current and current[key] is value for key, value in snapshot.items())


_PLANS: WeakKeyDictionary[FunctionType, _Plan] = WeakKeyDictionary()


def _parameters(init) -> tuple[_Parameter, ...]:
    signature = inspect.signature(init, eval_str=True)
    return tuple(
        _Parameter(name, p.annotation, p.default)
        for name, p in signature.parameters.items()
        if name not in ("self", "args", "kwargs")
    )


def constructor_parameters(cls: type) -> tuple[_Parameter, ...]:
    """Reuse signature metadata only. Instances are resolved by the calling container."""
    init = cls.__init__
    if init is object.__init__:
        return ()
    if (
        not isinstance(init, FunctionType)
        or hasattr(init, "__wrapped__")
        or hasattr(init, "__signature__")
        or hasattr(init, "__text_signature__")
    ):
        return _parameters(init)

    plan = _PLANS.get(init)
    if plan is not None and plan.matches(init):
        return plan.parameters

    bindings = {}
    for name, annotation in init.__annotations__.items():
        if isinstance(annotation, str):
            if name == "return" and annotation == "None":
                continue
            # Arbitrary expressions must be evaluated again on every construction.
            if not annotation.isidentifier() or annotation not in init.__globals__:
                return _parameters(init)
            bindings[annotation] = init.__globals__[annotation]
    code = init.__code__
    if (
        bindings
        or init.__defaults__
        or init.__kwdefaults__
        or code.co_flags & (inspect.CO_VARARGS | inspect.CO_VARKEYWORDS)
    ):
        parameters = _parameters(init)
    else:
        # Required positional and keyword-only arguments precede local variables.
        names = code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]
        empty = inspect.Parameter.empty
        parameters = tuple(
            _Parameter(name, init.__annotations__.get(name, empty), empty)
            for name in names
            if name not in ("self", "args", "kwargs")
        )
    _PLANS[init] = _Plan(
        init.__code__,
        init.__defaults__,
        dict(init.__kwdefaults__ or {}),
        init.__annotations__.copy(),
        bindings,
        parameters,
    )
    return parameters
