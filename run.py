from __future__ import annotations
import argparse
import sys
from pathlib import Path
import subprocess
import tomllib
from docker import run_script_with_docker
from benchmark.report import make_full_html_report

VERSIONS_FOLDER = Path("./versions")
SCRATCH_FOLDER = Path("./scratch")


class Benchmark:
    name: str
    script: str
    script_folder: Path
    libraries: list[Path | str]
    output: Path
    image: str
    extra_docker_commands: list[str]

    def __init__(
        self,
        name: str,
        script: str,
        script_folder: Path,
        libraries: list[Path | str],
        image: str | None = None,
        output: Path | None = None,
        extra_docker_commands: list[str] = [],
    ):
        self.name = name
        if output is None:
            output = SCRATCH_FOLDER / (name + ".txt")
        self.output = output
        if not script_folder.exists():
            raise Exception(f"Cannot find scripts folder {script_folder}")
        if not (script_folder / script).exists():
            raise Exception(f"Cannot find {script} within {script_folder}")
        self.script = script
        self.script_folder = script_folder
        for library in libraries:
            if isinstance(library, str):
                if library[:8] != "https://" and library[:7] != "http://":
                    raise Exception(f"Invalid url {libraries}")
            elif not library.exists():
                raise Exception(f"Invalid path {libraries}")
        self.libraries = libraries
        if image is None:
            python_version = sys.version_info
            image = f"python:{python_version.major}.{python_version.minor}"
        self.image = image
        self.extra_docker_commands = extra_docker_commands

    @property
    def libraries_as_str(self) -> list[str]:
        return [
            library.absolute().as_posix() if isinstance(library, Path) else library
            for library in self.libraries
        ]

    def run(
        self,
        force: bool = False,
        error_if_fail: bool = False,
    ) -> bool:
        if not force and self.output.exists():
            print(f"✓ refusing to repeat benchmark {self.name}")
            return True
        ok = run_script_with_docker(
            self.name,
            self.script,
            self.script_folder,
            self.image,
            self.libraries_as_str,
            self.output,
            self.extra_docker_commands,
        )
        if error_if_fail and not ok:
            raise Exception(f"Benchmark {self.name} failed")
        return ok


def get_git_branch(path):
    return subprocess.check_output(
        ["git", "-C", path, "rev-parse", "--abbrev-ref", "HEAD"],
        stderr=subprocess.DEVNULL,
        text=True,
    ).strip()


def is_seemps_folder(child: Path) -> bool:
    if child.is_dir():
        pyproject = child / "pyproject.toml"
        if pyproject.exists():
            with pyproject.open("rb") as f:
                toml = tomllib.load(f)
                name = toml["project"]["name"]
                return name.lower() == "seemps"
    return False


def collect_all_versions() -> list[Path]:
    return [child for child in VERSIONS_FOLDER.iterdir() if is_seemps_folder(child)]


def list_local_versions() -> None:
    for folder in collect_all_versions():
        print(f"- Folder {folder} has branch {get_git_branch(folder)}")


def get_mps_benchmarks() -> list[Benchmark]:
    return [
        Benchmark(
            name=version.name,
            script="benchmark_mps.py",
            script_folder=Path("./benchmark"),
            libraries=[version],
            extra_docker_commands=[
                "RUN pip install --no-cache-dir pyyaml",
            ],
        )
        for version in collect_all_versions()
    ] + [
        Benchmark(
            name="conda " + version.name,
            script="benchmark_mps.py",
            script_folder=Path("./benchmark"),
            libraries=[version],
            image="condaforge/miniforge3",
            extra_docker_commands=[
                "RUN conda install -y -q pyyaml c-compiler cxx-compiler",
            ],
        )
        for version in collect_all_versions()
    ]


def run_mps_benchmark(force: bool = False, error_if_fail: bool = True):
    for b in get_mps_benchmarks():
        b.run(force=force, error_if_fail=error_if_fail)


def get_mps_benchmark_files() -> list[tuple[str, Path]]:
    return [(b.name, b.output) for b in get_mps_benchmarks()]


def main():
    parser = argparse.ArgumentParser("run", description="Run benchmarks")
    parser.add_argument("--mps", action="store_true", help="Run MPS benchmarks")
    parser.add_argument("--html", action="store_true", help="Produce HTML report")
    parser.add_argument("--versions", action="store_true", help="List active versions")
    parser.add_argument("--force", action="store_true", help="Force benchmark rerun")
    args = parser.parse_args(sys.argv[1:])
    if args.versions:
        list_local_versions()
    if args.mps:
        run_mps_benchmark(force=args.force)
        if args.html:
            make_full_html_report(
                get_mps_benchmark_files(), Path("reports") / "mps.html"
            )


if __name__ == "__main__":
    main()
