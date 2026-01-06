# pyright: standard
import numpy as np
import sys
import seemps
from seemps.state import CanonicalMPS, GHZ, scprod, DEFAULT_STRATEGY, random_uniform_mps
from benchmark import BenchmarkSet, BenchmarkGroup  # type: ignore
from numpy_info import numpy_info

GENERATOR = np.random.default_rng(13221231)


def warmup(size, dtype=np.double):
    for _ in range(10):
        _ = np.empty(size, dtype=dtype)


def system_version():
    v = sys.version_info
    return (
        f"Python {v.major}.{v.minor}.{v.micro} NumPy {np.version.full_version}"
        + "\n"
        + numpy_info()
    )


def propagate_size(size):
    return (size,)


def make_ghz(size):
    return (GHZ(size),)


def make_two_ghz(size):
    return make_ghz(size) * 2


def scalar_product(A, B):
    scprod(A, B)


def random_mps(size, rng=np.random.default_rng(0x23211)):
    state = random_uniform_mps(2, size, 5)
    strategy = DEFAULT_STRATEGY
    return (state, strategy)


def canonicalize(state, strategy):
    return CanonicalMPS(state, strategy=strategy)


def simplify(state, strategy):
    return seemps.state.simplify(state, strategy=strategy)


def run_all():
    warmup(64 * 10 * 2 * 10)
    data = BenchmarkSet(
        name="Numpy",
        environment=system_version() + "\n" + str(np.show_config("dicts")),
        groups=[
            BenchmarkGroup.run(
                name="MPS",
                items=[
                    ("ghz", make_ghz, propagate_size),
                ],
            ),
            BenchmarkGroup.run(
                name="RMPS",
                items=[
                    ("scprod", scalar_product, make_two_ghz),
                    ("canonical", canonicalize, random_mps),
                    ("simplify", canonicalize, random_mps),
                ],
            ),
            BenchmarkGroup.run(
                name="CMPS",
                items=[
                    ("scprod", scalar_product, make_two_ghz),
                ],
            ),
        ],
    )
    data.write("stdout")


if __name__ == "__main__":
    try:
        run_all()
    except Exception as e:
        print(f"Exception found:\n{e}", file=sys.stderr)
