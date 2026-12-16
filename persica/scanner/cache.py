import json
import sys
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from persica.scanner.visitor import ClassMetadata
from persica.utils.logging import get_logger

_LOGGER = get_logger(__name__, "ScanCache")
_VERSION = 1


@dataclass(frozen=True, slots=True)
class ModuleScan:
    origin: str
    is_package: bool
    digest: str
    classes: tuple[ClassMetadata, ...]


def cache_path(directory: Path, roots: list[str]) -> Path:
    key = sha256(json.dumps(roots).encode()).hexdigest()
    return directory / f"persica-{sys.implementation.cache_tag}-v{_VERSION}-{key}.json"


def _decode(record: list) -> ModuleScan:
    if not isinstance(record, list):
        raise TypeError("Invalid module record")
    origin, package, digest, classes = record
    if not isinstance(origin, str) or not isinstance(package, bool) or not isinstance(digest, str):
        raise TypeError("Invalid module identity")
    if not isinstance(classes, list):
        raise TypeError("Invalid class list")
    metadata = []
    for name, parents in classes:
        if not isinstance(name, str) or not isinstance(parents, list) or not all(isinstance(p, str) for p in parents):
            raise TypeError("Invalid class metadata")
        metadata.append(ClassMetadata(name, tuple(parents)))
    return ModuleScan(origin, package, digest, tuple(metadata))


def _decode_modules(records: object) -> dict[str, ModuleScan]:
    if not isinstance(records, dict):
        raise TypeError("Invalid scan cache")
    return {name: _decode(record) for name, record in records.items()}


def load_cache(path: Path) -> dict[str, ModuleScan]:
    try:
        return _decode_modules(json.loads(path.read_bytes()))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        _LOGGER.warning("Ignoring unreadable scan cache %s: %s", path, exc)
        return {}


def save_cache(path: Path, modules: dict[str, ModuleScan]) -> None:
    records = {name: (m.origin, m.is_package, m.digest, m.classes) for name, m in modules.items()}
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            json.dump(records, file, separators=(",", ":"))
        temporary.replace(path)
    except OSError as exc:
        _LOGGER.warning("Cannot write scan cache %s: %s", path, exc)
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as cleanup_error:
                _LOGGER.debug("Cannot remove scan cache temporary file: %s", cleanup_error)
