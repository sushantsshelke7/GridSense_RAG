FROM node:22-alpine AS ui-build
WORKDIR /ui
COPY ui/package.json ./
RUN npm install --no-audit --no-fund
COPY ui/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
COPY app ./app
COPY data/documents ./data/documents
COPY data/chunks.jsonl ./data/chunks.jsonl
COPY --from=ui-build /ui/dist ./ui/dist
RUN useradd -m appuser && mkdir -p /app/index && chown -R appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=15s --retries=5 CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
