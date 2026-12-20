FROM python:3.11-slim AS builder
WORKDIR /orderservice
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen --no-dev --no-install-project
COPY . .

FROM python:3.11-slim
RUN pip uninstall -y setuptools wheel
RUN useradd --create-home appuser
WORKDIR /orderservice
COPY --from=builder --chown=appuser /orderservice /orderservice
USER appuser
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["/orderservice/.venv/bin/uvicorn", "services.orders.main:app", "--host", "0.0.0.0", "--port", "8000"]