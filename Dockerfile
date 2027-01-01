FROM python:3.15-slim

RUN useradd --uid 10001 --create-home app && mkdir -p /app/data && chown app /app/data
WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .

USER app
ENV DATA_DIR=/app/data
EXPOSE 8030
CMD ["uvicorn", "agent_crew.web:create_app", "--factory", "--host", "0.0.0.0", "--port", "8030"]
