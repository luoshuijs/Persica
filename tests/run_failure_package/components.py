from persica import AsyncComponent
from tests.run_failure_package import events


class RunFailureComponent(AsyncComponent):
    async def initialize(self):
        events.append("initialize")
        raise RuntimeError("run initialize failed")

    async def shutdown(self):
        events.append("shutdown")
