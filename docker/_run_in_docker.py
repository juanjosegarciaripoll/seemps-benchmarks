from pathlib import Path
import subprocess
import tempfile
import shutil
import sys
import threading
import queue


def _run_and_stream(cmd, check=True, **kwargs):
    """
    Run a subprocess command while streaming output to console and capturing it.

    Args:
        cmd: Command to run (list of strings)
        check: If True, raise CalledProcessError on non-zero exit
        **kwargs: Additional arguments (most are ignored, for compatibility)

    Returns:
        CompletedProcess with stdout and stderr captured
    """
    print(f"\n*Executing command:\n{' '.join(cmd)}")
    process = subprocess.Popen(
        cmd,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=0,  # Unbuffered
    )

    stdout_lines = []
    stderr_lines = []
    output_queue = queue.Queue()

    def reader(pipe, pipe_name):
        """Read from pipe and put lines in queue."""
        try:
            for line in iter(pipe.readline, ""):
                if line:
                    output_queue.put((pipe_name, line))
            pipe.close()
        except Exception:
            output_queue.put((pipe_name, None))

    # Start threads to read stdout and stderr simultaneously
    stdout_thread = threading.Thread(target=reader, args=(process.stdout, "stdout"))
    stderr_thread = threading.Thread(target=reader, args=(process.stderr, "stderr"))
    stdout_thread.daemon = True
    stderr_thread.daemon = True
    stdout_thread.start()
    stderr_thread.start()

    # Process output as it comes in
    active_threads = 2
    while active_threads > 0:
        try:
            pipe_name, line = output_queue.get(timeout=0.1)
            if line is None:
                active_threads -= 1
                continue

            if pipe_name == "stdout":
                print(line, end="", flush=True)
                stdout_lines.append(line)
            else:  # stderr
                print(line, end="", file=sys.stderr, flush=True)
                stderr_lines.append(line)
        except queue.Empty:
            # Check if process has finished
            if process.poll() is not None:
                # Give threads a moment to finish
                stdout_thread.join(timeout=0.1)
                stderr_thread.join(timeout=0.1)
                if not stdout_thread.is_alive() and not stderr_thread.is_alive():
                    break

    # Wait for process to complete
    process.wait()

    stdout_text = "".join(stdout_lines)
    stderr_text = "".join(stderr_lines)

    # Check return code
    if check and process.returncode != 0:
        raise subprocess.CalledProcessError(
            process.returncode, cmd, stdout_text, stderr_text
        )

    # Return a CompletedProcess-like object
    return subprocess.CompletedProcess(
        cmd, process.returncode, stdout_text, stderr_text
    )


def run_script_with_docker(
    name: str,
    script_filename: str,
    script_folder: Path,
    docker_image: str,
    libraries: list[str],
    output_file: Path,
    extra_docker_commands: list[str],
) -> bool:
    """
    Run a script using Docker with a specific library version.

    Args:
        name: Identifier for this benchmark run
        script_filename: Name of the Python file to run in the container
        script_folder: Path to folder containing the script
        docker_image: Name of the Docker base image (e.g., "python:3.11")
        libraries: List of either a git URL or a local folder path for each library
        output_file: Path to save the script output

    Returns:
        True if successful

    Raises:
        Exception: If image creation or script execution fails
    """
    version_id = f"v{name.lower().replace(' ', '_')}_{docker_image.replace(':', '_').replace('/', '_')}"
    print(f"\n{'=' * 60}")
    print(f"Running script for version: {version_id}")
    print(f"Docker image: {docker_image}")
    print(f"Libraries: {libraries}")
    print(f"{'=' * 60}\n")

    image_name = None
    try:
        # Prepare the Docker image with the library installed
        image_name = _prepare_docker_image(
            docker_image, libraries, version_id, extra_docker_commands
        )

        # Run the script in the container
        output = _run_script_in_container(
            image_name,
            script_folder,
            script_filename,
        )

        # Save results
        with output_file.open("w") as f:
            f.write(output)
        print(f"\n✓ script completed successfully for {version_id}")
        return True

    finally:
        # Clean up the Docker image
        if image_name is not None:
            _cleanup_docker_image(image_name)


def _prepare_docker_image(
    base_image: str,
    libraries: list[str],
    version_id: str,
    extra_docker_commands: list[str],
) -> str:
    """
    Prepare a Docker image with the library installed from source.

    Args:
        base_image: Base Docker image to use
        source: Git URL or local folder path
        version_id: Unique identifier for this version

    Returns:
        Name of the prepared Docker image

    Raises:
        Exception: If git clone or docker build fails
    """
    image_name = f"script_{version_id}:latest"

    # Create a temporary directory for the Dockerfile
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        # tmpdir_path = Path("./tmp").resolve()
        dockerfile_content = f"""FROM {base_image}
WORKDIR /app
{"\n".join(extra_docker_commands)}"""
        for n, source in enumerate(libraries):
            # Determine if source is a git URL or local path
            is_git = (
                source.startswith("http://")
                or source.startswith("https://")
                or source.startswith("git@")
            )
            repo_name = f"library_source{n + 1:03d}"
            repo_path = tmpdir_path / repo_name
            if is_git:
                # Clone the repository first
                print(f"Cloning repository: {source}")
                try:
                    _run_and_stream(
                        ["git", "clone", source, str(repo_path)],
                        check=True,
                    )
                except subprocess.CalledProcessError as e:
                    print("✗ Git clone failed")
                    raise Exception(f"Failed to clone repository: {source}") from e
            else:
                # Local folder - copy it
                source_path = Path(source).resolve()
                if not source_path.exists():
                    raise ValueError(f"Source path does not exist: {source}")
                shutil.copytree(source_path, repo_path)

                # Create Dockerfile for local source
            dockerfile_content += f"\nCOPY {repo_name} /app/{repo_name}"
            dockerfile_content += f"\nRUN pip install --no-cache-dir /app/{repo_name}"

        # Write Dockerfile
        dockerfile_path = tmpdir_path / "Dockerfile"
        with dockerfile_path.open("w") as f:
            f.write(dockerfile_content)

        # Build the image
        print(f"Building Docker image: {image_name}")
        print(f"Docker content:\n{dockerfile_content}")
        try:
            _run_and_stream(
                [
                    "docker",
                    "build",
                    "-D",
                    "--progress",
                    "plain",
                    "-t",
                    image_name,
                    str(tmpdir_path),
                ],
                check=True,
            )
        except subprocess.CalledProcessError as e:
            print("✗ Docker build failed")
            raise Exception(f"Failed to build Docker image: {image_name}") from e

    return image_name


def _run_script_in_container(
    image_name: str,
    script_folder: Path,
    script_filename: str,
) -> str:
    """
    Run the script inside a Docker container.

    Args:
        image_name: Name of the Docker image to use
        script_folder: Local folder containing script
        script_filename: Name of the script file to run

    Returns:
        Output from the script run
    """
    script_folder_abs = script_folder.resolve()

    print(f"Running script: {script_filename}")

    # Run the container with the script folder mounted
    result = _run_and_stream(
        [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{script_folder_abs}:/scripts:ro",
            "-w",
            "/scripts",
            image_name,
            "python",
            script_filename,
        ],
        check=True,
    )

    return result.stdout


def _cleanup_docker_image(image_name: str) -> None:
    """
    Remove a Docker image.

    Args:
        image_name: Name of the Docker image to remove
    """
    print(f"Cleaning up Docker image: {image_name}")
    try:
        _run_and_stream(
            ["docker", "rmi", "-f", image_name],
            check=True,
        )
        print(f"✓ Removed image: {image_name}")
    except subprocess.CalledProcessError as e:
        print(f"⚠ Warning: Failed to remove image {image_name}")
        print(f"stderr: {e.stderr}")
