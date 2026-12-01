import os
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "_config_framework.py"
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def _run(code: str, env_value: str | None = None, hidden_modules: tuple[str, ...] = ()) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("NBPRINT_CONFIG_BACKEND", None)
    if env_value is not None:
        env["NBPRINT_CONFIG_BACKEND"] = env_value
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", f"import sys\nsys.modules.update(dict.fromkeys({hidden_modules!r}))\n{code}"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _framework_under(
    env_value: str | None, hidden_modules: tuple[str, ...] = (), code: str = "print(module.CONFIG_FRAMEWORK)"
) -> subprocess.CompletedProcess[str]:
    load = (
        "import importlib.util; "
        f"spec = importlib.util.spec_from_file_location('_config_framework', {str(MODULE_PATH)!r}); "
        "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); "
    )
    return _run(load + code, env_value, hidden_modules)


@pytest.mark.parametrize("env_value", [None, "", "lerna", "lernaa"])
def test_lerna_is_preferred_when_available(env_value):
    pytest.importorskip("hydra")
    pytest.importorskip("lerna")
    result = _framework_under(env_value)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "lerna"


@pytest.mark.parametrize("env_value", ["hydra", " HYDRA "])
def test_hydra_can_be_selected_explicitly(env_value):
    pytest.importorskip("hydra")
    result = _framework_under(env_value)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "hydra"


@pytest.mark.parametrize("env_value", [None, "lerna"])
def test_hydra_is_used_when_lerna_is_unavailable(env_value):
    pytest.importorskip("hydra")
    result = _framework_under(env_value, hidden_modules=("lerna",))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "hydra"


def test_explicit_unavailable_hydra_fails_clearly():
    result = _framework_under("hydra", hidden_modules=("hydra",))
    assert result.returncode != 0
    assert "NBPRINT_CONFIG_BACKEND=hydra requires the 'hydra-core' package" in result.stderr


def test_missing_frameworks_fail_clearly():
    result = _framework_under(None, hidden_modules=("hydra", "lerna"))
    assert result.returncode != 0
    assert "requires 'lerna' or 'hydra-core'" in result.stderr


def test_import_does_not_require_a_backend():
    result = _framework_under(None, hidden_modules=("hydra", "lerna"), code="print('imported')")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "imported"


def test_backend_selection_is_cached_across_api_accesses():
    pytest.importorskip("hydra")
    pytest.importorskip("lerna")
    code = (
        "import os; print(module.CONFIG_FRAMEWORK); "
        "os.environ['NBPRINT_CONFIG_BACKEND'] = 'hydra'; "
        "print(module.CONFIG_FRAMEWORK); print(module.compose.__module__.split('.')[0])"
    )
    result = _framework_under(None, code=code)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["lerna", "lerna", "lerna"]


@pytest.mark.parametrize("backend", ["lerna", "hydra"])
def test_group_additions_resolve_from_the_config_root(backend):
    pytest.importorskip(backend)
    code = dedent(f"""
        from pathlib import Path
        import nbprint.config.hydra as package
        from nbprint._config_framework import CONFIG_FRAMEWORK, compose, initialize_config_dir
        assert CONFIG_FRAMEWORK == {backend!r}, CONFIG_FRAMEWORK
        overrides = ["nbprint=inline", "+context=string1", "hydra.searchpath=[file://{EXAMPLES / "ccflow"}]"]
        with initialize_config_dir(config_dir=str(Path(package.__file__).parent)):
            cfg = compose(config_name="nbprint", overrides=overrides)
        print(cfg.nbprint.name, cfg.context.string)
    """)
    result = _run(code, backend)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "inline STRING1"
