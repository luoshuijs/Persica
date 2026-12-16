from persica import AsyncComponent
from tests.lifecycle_rescan_package import events


class RescanLifecycleComponent(AsyncComponent):
    async def initialize(self):
        events.append("initialize:rescan")

    async def shutdown(self):
        events.append("shutdown:rescan")
