# Candidate B: build all wheels in a disposable stage, install in a slim runtime.
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1
WORKDIR /build
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml MANIFEST.in README.md ./
COPY requirements/runtime.lock ./requirements/runtime.lock
COPY config.py flasky.py boot.sh ./
COPY app ./app
COPY migrations ./migrations
RUN pip wheel --constraint requirements/runtime.lock --wheel-dir=/wheels '.[server]'

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 FLASK_APP=flasky.py FLASK_CONFIG=docker DATABASE_URL=sqlite:////tmp/flasky.sqlite
WORKDIR /app
COPY --from=builder /wheels /wheels
COPY --from=builder /build/requirements/runtime.lock /runtime.lock
RUN pip install --no-cache-dir --no-index --find-links=/wheels --constraint /runtime.lock 'flasky[server]' \
    && rm -rf /wheels /runtime.lock \
    && useradd --create-home --uid 10001 flasky
COPY boot.sh ./boot.sh
COPY migrations ./migrations
RUN chmod 0555 /app/boot.sh
USER 10001:10001
EXPOSE 5000
ENTRYPOINT ["./boot.sh"]
