FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /workspace

COPY requirements.txt requirements-demo.txt pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install -r requirements-demo.txt \
    && python -m pip install --no-deps .

COPY configs ./configs
COPY scripts ./scripts

ENV PYTHONPATH=/workspace/src
CMD ["cascadeflow", "doctor"]
