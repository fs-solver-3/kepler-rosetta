FROM python:3.13-slim-bookworm@sha256:a1165e272e578941b84abc79e4ab38a0305cd12803a5c4247979ac7655f4d641
RUN pip install --no-cache-dir numpy==2.5.5 scipy==1.18.1 pandas==3.1.2 python-dateutil==4.0.0 tzdata==2026.6 scikit-learn==1.10.0 joblib==1.6.0 cloudpickle==3.1.3 narwhals==2.31.0 threadpoolctl==3.8.0
ENV OMP_NUM_THREADS=2
ENV MKL_NUM_THREADS=2
ENV OPENBLAS_NUM_THREADS=2
WORKDIR /app
COPY data /app/data
