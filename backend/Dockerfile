FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy requirements first for better layer caching
COPY requirements.txt ./

# Use BuildKit cache for pip to speed up installs on rebuilds
# (Docker 23+ with BuildKit):
# docker build --progress=plain .
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --upgrade pip && \
    pip install --disable-pip-version-check -r requirements.txt

# Copy the rest of the source
COPY . .

CMD ["python", "main.py"]


