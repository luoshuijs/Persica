import pytest

from persica import ApplicationBuilder, ApplicationContext, Container, NoSuchParameterException
from persica.scanner.path import ClassPathScanner
from tests.outside_components import OutsideLoadedComponent
from tests.sample_cross_boundary_chain.module_a import CrossBoundaryRootComponent
from tests.sample_cross_boundary_chain.module_b import CrossBoundaryLeafComponent
from tests.sample_cross_boundary_module import LocalCrossBoundaryComponent
from tests.sample_module import ScannedModuleComponent, ScannedModuleProduct
from tests.sample_non_framework_boundary.safe_component import SafeBoundaryComponent
from tests.sample_registry_root.component_module import RootScannedComponent


def test_only_local_components_and_processors_are_registered():
    app = ApplicationBuilder().scan("tests.sample_module").build()
    app.context.run()

    assert isinstance(app.container.resolve(ScannedModuleComponent), ScannedModuleComponent)
    assert app.container.resolve(ScannedModuleProduct).processed
    with pytest.raises(NoSuchParameterException):
        app.container.resolve(OutsideLoadedComponent)


@pytest.mark.parametrize(
    ("package", "component"),
    [
        ("tests.sample_registry_root", RootScannedComponent),
        ("tests.sample_non_framework_boundary", SafeBoundaryComponent),
        ("tests.sample_cross_boundary_module", LocalCrossBoundaryComponent),
    ],
)
def test_scanning_finds_local_classes_without_loading_broken_unrelated_modules(package, component):
    app = ApplicationBuilder().scan(package).build()
    app.context.run()
    assert isinstance(app.container.resolve(component), component)


def test_registry_imports_scanned_descendants_of_external_framework_seed():
    app = ApplicationBuilder().scan("tests.sample_cross_boundary_chain").build()
    app.context.run()
    assert {type(obj) for obj in app.container.resolve_all(CrossBoundaryRootComponent)} == {
        CrossBoundaryRootComponent,
        CrossBoundaryLeafComponent,
    }


def test_changing_roots_replaces_scanned_objects_and_preserves_manual_registrations():
    container = Container()
    container.register(OutsideLoadedComponent)
    scanner = ClassPathScanner(["tests.sample_module"])
    context = ApplicationContext(container, scanner)
    context.run()
    assert container.resolve(ScannedModuleProduct).processed
    scanner.default_base_packages = ["tests.sample_registry_root"]
    context.run()
    assert isinstance(container.resolve(RootScannedComponent), RootScannedComponent)
    assert isinstance(container.resolve(OutsideLoadedComponent), OutsideLoadedComponent)
    with pytest.raises(NoSuchParameterException):
        container.resolve(ScannedModuleProduct)
