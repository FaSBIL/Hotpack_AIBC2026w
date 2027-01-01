FROM ghcr.io/astral-sh/uv:0.14.0-python3.12-trixie-slim
WORKDIR /app
# 내 폴더의 api/가 /app을 덮으므로, 설치한 패키지는 가려지지 않게 /app 밖에 둔다
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked
COPY . .
CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
