from persica import Component, PostProcessor
from tests.outside_components import ExternalBaseComponent


class DirectModuleBase:
    pass


class DirectModuleChild(DirectModuleBase):
    pass


class ScannedModuleComponent(Component):
    pass


class ScannedModuleProduct(Component):
    processed = False


class ScannedModuleProcessor(PostProcessor[ScannedModuleProduct]):
    def process(self, instance: ScannedModuleProduct) -> ScannedModuleProduct:
        instance.processed = True
        return instance


class LocalInheritedComponent(ExternalBaseComponent):
    pass
