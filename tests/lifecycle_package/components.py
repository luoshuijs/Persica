from persica import AsyncComponent
from tests.lifecycle_package import events


class LateComponent(AsyncComponent, order=20):
    async def initialize(self):
        events.append("initialize:late")

    async def shutdown(self):
        events.append("shutdown:late")


class EarlyComponent(AsyncComponent, order=10):
    async def initialize(self):
        events.append("initialize:early")

    async def shutdown(self):
        events.append("shutdown:early")


class DefaultOrderComponent(AsyncComponent):
    async def initialize(self):
        events.append("initialize:default")

    async def shutdown(self):
        events.append("shutdown:default")
