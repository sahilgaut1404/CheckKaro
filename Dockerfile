FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN VITE_API_URL=/api npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DJANGO_SETTINGS_MODULE=config.production
WORKDIR /app
COPY backend/requirements.txt backend/requirements-live.txt ./
RUN pip install --no-cache-dir -r requirements-live.txt
RUN useradd -m -u 10001 checkkaro && chown checkkaro /app
COPY --chown=checkkaro backend/ ./
COPY --from=ui --chown=checkkaro /ui/dist/ /app/web/
RUN sed -i 's/\r$//' start-render.sh
USER checkkaro
EXPOSE 10000
CMD ["sh", "start-render.sh"]
