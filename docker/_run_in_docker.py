from pathlib import Path
import subprocess
import tempfile
import shutil


def run_script_with_docker(
    name: str,
    script_filename: str,
    script_folder: Path,
    docker_image: str,
    source: str,
    output_file: Path,
) -> bool:
    """
    Run a script using Docker with a specific library version.

    Args:
        name: Identifier for this benchmark run
        script_filename: Name of the Python file to run in the container
        script_folder: Path to folder containing the script
        docker_image: Name of the Docker base image (e.g., "python:3.11")
        source: Either a git URL or a local folder path for the library
        output_file: Path to save the script output

    Returns:
        True if successful

    Raises:
        Exception: If image creation or script execution fails
    """
    version_id = f"v{name}_{docker_image.replace(':', '_').replace('/', '_')}"
    print(f"\n{'=' * 60}")
    print(f"Running script for version: {version_id}")
    print(f"Docker image: {docker_image}")
    print(f"Source: {source}")
    print(f"{'=' * 60}\n")

    image_name = None
    try:
        # Prepare the Docker image with the library installed
        image_name = _prepare_docker_image(docker_image, source, version_id)

        # Run the script in the container
        output = _run_script_in_container(
            image_name,
            script_folder,
            script_filename,
        )

        # Save results
        with output_file.open("w") as f:
            f.write(output)
        print(f"✓ script completed successfully for {version_id}")
        return True

    finally:
        # Clean up the Docker image
        if image_name is not None:
            _cleanup_docker_image(image_name)


def _prepare_docker_image(base_image: str, source: str, version_id: str) -> str:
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

    # Determine if source is a git URL or local path
    is_git = (
        source.startswith("http://")
        or source.startswith("https://")
        or source.startswith("git@")
    )

    # Create a temporary directory for the Dockerfile
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)

        if is_git:
            # Clone the repository first
            repo_name = "library_source"
            repo_path = tmpdir_path / repo_name
            print(f"Cloning repository: {source}")
            try:
                subprocess.run(
                    ["git", "clone", source, str(repo_path)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            except subprocess.CalledProcessError as e:
                print("✗ Git clone failed:")
                print(f"stdout: {e.stdout}")
                print(f"stderr: {e.stderr}")
                raise Exception(f"Failed to clone repository: {source}") from e

            # Create Dockerfile for git source
            dockerfile_content = f"""FROM {base_image}
WORKDIR /app
COPY {repo_name} /app/library
RUN pip install --no-cache-dir /app/library
"""
        else:
            # Local folder - copy it
            source_path = Path(source).resolve()
            if not source_path.exists():
                raise ValueError(f"Source path does not exist: {source}")

            dest_path = tmpdir_path / "library_source"
            shutil.copytree(source_path, dest_path)

            # Create Dockerfile for local source
            dockerfile_content = f"""FROM {base_image}
WORKDIR /app
COPY library_source /app/library
RUN pip install --no-cache-dir /app/library
"""

        # Write Dockerfile
        dockerfile_path = tmpdir_path / "Dockerfile"
        with dockerfile_path.open("w") as f:
            f.write(dockerfile_content)

        # Build the image
        print(f"Building Docker image: {image_name}")
        try:
            subprocess.run(
                ["docker", "build", "-t", image_name, str(tmpdir_path)],
                check=True,
                capture_output=True,
                text=True,
            )
        except subprocess.CalledProcessError as e:
            print("✗ Docker build failed:")
            print(f"stdout: {e.stdout}")
            print(f"stderr: {e.stderr}")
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
    result = subprocess.run(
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
        capture_output=True,
        text=True,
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
        subprocess.run(
            ["docker", "rmi", "-f", image_name],
            check=True,
            capture_output=True,
            text=True,
        )
        print(f"✓ Removed image: {image_name}")
    except subprocess.CalledProcessError as e:
        print(f"⚠ Warning: Failed to remove image {image_name}")
        print(f"stderr: {e.stderr}")
