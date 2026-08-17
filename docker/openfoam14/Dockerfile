FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# OpenFOAM Foundation v14 packages are officially provided for Ubuntu 24.04.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates wget gnupg software-properties-common \
        python3 python3-venv python3-pip \
    && wget -qO /etc/apt/trusted.gpg.d/openfoam.asc https://dl.openfoam.org/gpg.key \
    && add-apt-repository -y "http://dl.openfoam.org/ubuntu main dev" \
    && apt-get update \
    && apt-get install -y --no-install-recommends openfoam14 \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/cascadeflow-venv
ENV PATH=/opt/cascadeflow-venv/bin:$PATH
WORKDIR /workspace

COPY requirements.txt requirements-demo.txt pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install -r requirements-demo.txt \
    && python -m pip install --no-deps .

COPY docker/openfoam14/entrypoint.sh /usr/local/bin/openfoam-entrypoint
RUN chmod +x /usr/local/bin/openfoam-entrypoint
COPY configs ./configs
COPY scripts ./scripts

ENV PYTHONPATH=/workspace/src
ENTRYPOINT ["/usr/local/bin/openfoam-entrypoint"]
CMD ["foamRun", "-help"]
