from persica import AsyncComponent
from tests.lifecycle_failure_package import events


class SuccessfulComponent(AsyncComponent, order=10):
    async def initialize(self):
        events.append("initialize:success")


class FailingComponent(AsyncComponent, order=20):
    async def initialize(self):
        events.append("initialize:failure")
        raise RuntimeError("initialize failed")
