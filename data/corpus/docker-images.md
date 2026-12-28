# Docker Images and Containers

A Docker image is a read-only template made of stacked filesystem layers. A container is a running instance of an image with a thin writable layer on top.

## Layers and caching

Each instruction in a Dockerfile, such as RUN, COPY or ADD, creates a new layer. Docker caches layers and reuses them when the instruction and its inputs have not changed. Because a change invalidates the cache for that layer and every layer after it, Dockerfiles should copy dependency manifests and install dependencies before copying the application source code. That way, editing source code does not force a full reinstall of dependencies.

## Multi-stage builds

A multi-stage build uses several FROM instructions in one Dockerfile. An early stage contains compilers and build tools, and a later stage copies only the built artifacts with COPY --from=builder. The final image is much smaller and has fewer packages that could contain vulnerabilities.

## Smaller and safer images

Slim or distroless base images reduce size and attack surface. A .dockerignore file keeps files such as .git, node_modules and local secrets out of the build context. Containers should run as a non-root user, set with the USER instruction.

## CMD versus ENTRYPOINT

ENTRYPOINT defines the executable that always runs, while CMD supplies default arguments that can be overridden on the docker run command line. Using the exec form, such as CMD ["python", "app.py"], makes the process PID 1 so it receives signals like SIGTERM directly and can shut down gracefully.

## Volumes

Data written inside a container's writable layer is lost when the container is removed. Volumes store data outside the container lifecycle and are the right place for databases and other persistent state.
