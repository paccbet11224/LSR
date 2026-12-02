# Build with D:/LSR as context, and a separate named context for pinned upstream.
FROM python:3.12-slim-bookworm@sha256:d50fb7611f86d04a3b0471b46d7557818d88983fc3136726336b2a4c657aa30b
USER root
RUN apt-get update && apt-get install -y --no-install-recommends bash git sqlite3 ripgrep libseccomp2 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=upstream docker/openclaw/requirements.lock /opt/hb-toolchain.lock
RUN python -m pip install --no-cache-dir -r /opt/hb-toolchain.lock
COPY benchmarks/harness_bench/docker/requirements.lock /opt/lsr-requirements.lock
RUN python -m pip install --no-cache-dir -r /opt/lsr-requirements.lock
COPY src/lsr /opt/lsr-src/lsr
COPY benchmarks/__init__.py /opt/lsr-src/benchmarks/__init__.py
COPY benchmarks/harness_bench /opt/lsr-src/benchmarks/harness_bench
COPY benchmarks/harness_bench/docker/entrypoint.sh /opt/harness/bin/run
RUN chmod 0755 /opt/harness/bin/run && useradd --uid 1000 --create-home harness \
    && mkdir -p /workspace /runtime /state /trace && chown -R 1000:1000 /workspace /runtime /state /trace
ENV PYTHONPATH=/opt/lsr-src LSR_BENCH_OCI=1 PYTHONDONTWRITEBYTECODE=1 HOME=/state
USER 1000:1000
WORKDIR /workspace
ENTRYPOINT ["/opt/harness/bin/run"]
