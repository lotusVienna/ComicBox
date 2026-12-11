<<<<<<< HEAD
# Build the existing GalleryToCbxWeb downloader from source.
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS gallery-build
WORKDIR /src
COPY gallerytocbx/GalleryToCbxWeb.csproj ./
RUN dotnet restore
COPY gallerytocbx/ ./
RUN dotnet publish -c Release -o /publish --no-restore

# One ComicBox image: Python/FastAPI + the original .NET/Playwright worker.
# The worker binds only to 127.0.0.1 and is not exposed as a second service.
FROM mcr.microsoft.com/playwright/dotnet:v1.49.0-noble
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DOTNET_CLI_HOME=/tmp/dotnet \
    HOME=/tmp \
    DATA_DIR=/imports \
    CONFIG_DIR=/data/gallery-config \
    PORT=8781 \
    COMICBOX_GALLERY_WORKER_URL=http://127.0.0.1:8781

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-venv ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
WORKDIR /app
COPY server/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY server/app ./app
COPY server/web ./web
COPY --from=gallery-build /publish /opt/gallery
COPY server/entrypoint.sh /entrypoint.sh
RUN chmod 755 /entrypoint.sh \
    && useradd --system --uid 10001 --create-home comicbox \
    && mkdir -p /data /imports /tmp/dotnet \
    && chown -R 10001:10001 /app /opt/gallery /data /imports /tmp/dotnet
USER 10001:10001
EXPOSE 8780
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8780/api/health', timeout=3)"
ENTRYPOINT ["/entrypoint.sh"]
=======
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY web ./web
RUN useradd --system --uid 10001 --create-home comicbox \
    && mkdir -p /data \
    && chown -R comicbox:comicbox /app /data
USER comicbox

EXPOSE 8780
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8780/api/health', timeout=3)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8780"]
>>>>>>> d728d7ae38818ed77d764ef68b321e71a3183345
