"""Select nbprint's configuration backend.

Lerna is preferred when available, otherwise Hydra is used. Set
``NBPRINT_CONFIG_BACKEND=hydra`` to require Hydra. Selection occurs on first API access.
"""

import importlib
import os
from functools import cache, partial
from types import ModuleType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from lerna import compose, initialize_config_dir, main
    from lerna.utils import instantiate

    CONFIG_FRAMEWORK: str

__all__ = (
    "CONFIG_FRAMEWORK",
    "compose",
    "initialize_config_dir",
    "instantiate",
    "main",
)

_ENV_VAR = "NBPRINT_CONFIG_BACKEND"


@cache
def _get_framework() -> ModuleType:
    requested = os.environ.get(_ENV_VAR, "").strip().lower()
    frameworks = ("hydra",) if requested == "hydra" else ("lerna", "hydra")
    for name in frameworks:
        try:
            return importlib.import_module(name)
        except ModuleNotFoundError as error:  # noqa: PERF203
            if error.name != name:
                raise
    if requested == "hydra":
        msg = f"{_ENV_VAR}=hydra requires the 'hydra-core' package"
        raise ImportError(msg)
    msg = "Configuration requires 'lerna' or 'hydra-core'; install one to use nbprint"
    raise ImportError(msg)


def __getattr__(name: str) -> Any:  # noqa: ANN401
    if name == "CONFIG_FRAMEWORK":
        return _get_framework().__name__
    if name in ("main", "initialize_config_dir"):
        framework = _get_framework()
        func = getattr(framework, name)
        # Without version_base, Hydra falls back to 1.1 behavior (changing into the run directory) and warns;
        # Lerna deprecates the argument, so it is only passed to Hydra.
        return partial(func, version_base=None) if framework.__name__ == "hydra" else func
    if name == "compose":
        return _get_framework().compose
    if name == "instantiate":
        return importlib.import_module(f"{_get_framework().__name__}.utils").instantiate
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)
