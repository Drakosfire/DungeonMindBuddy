FROM python:3.13.17-slim-trixie@sha256:d98cc29d3266e535dd9da1099688d9cb3ca4753813571e071763d17725460962
RUN pip install --only-binary=:all: --no-cache-dir \
    'torch @ https://download-r2.pytorch.org/whl/cpu/torch-2.6.0%2Bcpu-cp313-cp313-linux_x86_64.whl#sha256=e70ee2e37ad27a90201d101a41c2e10df7cf15a9ebd17c084f54cf2518c57bdf' \
    numpy==2.2.3 transformers==4.49.0 tokenizers==0.21.0 safetensors==0.5.3 onnxruntime==1.32.0
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1 HOME=/tmp
WORKDIR /app
COPY src/rules_precision /app/rules_precision
USER 10001:10001
ENTRYPOINT ["python", "-m", "rules_precision.hosted_worker"]
