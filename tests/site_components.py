from persica import Application, AsyncComponent, Component, PostProcessor


class Site(Component, abstract=True):
    pass


class FirstSite(Site):
    pass


class SecondSite(Site):
    pass


class SitesManager(Component):
    def __init__(self, sites: list[Site], application: Application):
        self.sites = sites
        self.application = application


class Command(AsyncComponent, order=-5):
    def __init__(self):
        self.ready = False

    async def initialize(self):
        self.ready = self.processor.ready


class CommandProcessor(AsyncComponent, PostProcessor[Command]):
    def __init__(self):
        self.ready = False

    def process(self, obj):
        obj.processor = self
        return obj

    async def initialize(self):
        self.ready = True
