FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    graphviz \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
RUN pip install --no-cache-dir ".[all-llm]"

COPY src/ src/
COPY .env.example .env

EXPOSE 8080

CMD ["uvicorn", "eveng_compiler.main:app", "--host", "0.0.0.0", "--port", "8080"]
