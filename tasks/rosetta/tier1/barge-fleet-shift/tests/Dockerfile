FROM python:3.13-slim-bookworm@sha256:a1165e272e578941b84abc79e4ab38a0305cd12803a5c4247979ac7655f4d641
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /opt/verifier-requirements.txt
RUN pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5 -r /opt/verifier-requirements.txt && pip check
COPY . /tests/
RUN mkdir -p /app
