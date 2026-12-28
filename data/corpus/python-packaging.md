# Python Packaging Basics

Python projects are distributed as packages that tools such as pip can install from the Python Package Index (PyPI).

## pyproject.toml

Modern projects describe their metadata and build configuration in a file named pyproject.toml, standardized by PEP 518 and PEP 621. The [build-system] table names the build backend, such as setuptools or hatchling, and the [project] table lists the name, version, dependencies and supported Python versions. This replaced the older pattern of running arbitrary code in setup.py to declare metadata.

## Wheels and source distributions

A source distribution, or sdist, is a .tar.gz archive containing the source code; installing it may require compiling extensions. A wheel is a pre-built .whl archive that pip can install by unpacking files, which is much faster and needs no compiler. Wheel file names encode compatibility tags: for example, a tag of py3-none-any means pure Python that runs on any platform, while cp312-cp312-manylinux_2_17_x86_64 targets CPython 3.12 on 64-bit Linux.

## Virtual environments

A virtual environment is an isolated directory with its own Python interpreter and site-packages folder. It is created with python -m venv .venv and activated with source .venv/bin/activate on macOS and Linux. Each project should use its own environment so that dependency versions do not conflict between projects.

## Pinning dependencies

Libraries should declare compatible version ranges, while applications should pin exact versions in a lock file so deployments are reproducible. The pip freeze command prints the exact installed versions, and tools such as pip-tools, Poetry and uv generate lock files automatically.
