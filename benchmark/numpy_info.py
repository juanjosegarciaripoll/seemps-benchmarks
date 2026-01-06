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
        config_str = _conda_blas_backend() + "\n" + config_str
    return config_str


def _in_conda() -> bool:
    return "CONDA_PREFIX" in os.environ


def _conda_blas_backend():
    try:
        out = subprocess.check_output(
            ["conda", "list", "libblas"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out
    except Exception:
        return "Unknown Conda libraries"
