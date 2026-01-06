import numpy as np
import subprocess
import os
import io
from contextlib import redirect_stdout


def numpy_info() -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        np.show_config()
    config_str = buf.getvalue()
    if _in_conda():
        config_str = _conda_libraries() + "\n" + config_str
    else:
        config_str = _pip_libraries() + "\n" + config_str
    return config_str


def _in_conda() -> bool:
    return "CONDA_PREFIX" in os.environ


def _conda_libraries():
    try:
        out = subprocess.check_output(
            ["conda", "list"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out
    except Exception:
        return "Unknown Conda libraries"


def _pip_libraries():
    try:
        out = subprocess.check_output(
            ["pip", "list"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out
    except Exception:
        return "Unknown Conda libraries"
