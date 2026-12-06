# Built from the repository, not from server/: `docker build -f server/Dockerfile .`
FROM python:3.14-slim
COPY pyproject.toml /dk/
COPY src /dk/src
COPY server/pyproject.toml /src/
COPY server/src /src/src
RUN pip install --no-cache-dir /dk /src && rm -rf /dk /src
ENV PYTHONUNBUFFERED=1
USER 1000:1000
CMD ["python", "-m", "dkserver"]
