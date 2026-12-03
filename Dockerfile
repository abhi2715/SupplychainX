# syntax=docker/dockerfile:1
# Targets:  backend  -> API only (used by docker-compose)
#           app      -> API + compiled React app in one service (default; used for hosting)

FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS backend
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY backend/alembic.ini backend/start.sh backend/
COPY database database
COPY data data
RUN useradd --system --no-create-home appuser
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=60s --retries=6 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'))"
CMD ["sh", "backend/start.sh"]

FROM backend AS app
COPY --from=web /web/dist frontend/dist
