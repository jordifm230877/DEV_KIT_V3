FROM python:3.14-slim
COPY pyproject.toml /src/
COPY src /src/src
RUN pip install --no-cache-dir /src && rm -rf /src
ENV PYTHONUNBUFFERED=1
USER 1000:1000
CMD ["python", "-m", "dkserver"]
