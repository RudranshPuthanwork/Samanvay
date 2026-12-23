# Console build
FROM node:20-slim AS console
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json vite.config.ts postcss.config.js tailwind.config.js index.html ./
COPY scripts/ scripts/
COPY public/ public/
COPY src/ src/
COPY case-study/ case-study/
RUN npm run build

# Server
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY samanvay/ samanvay/
COPY public/ public/
COPY --from=console /app/dist/ dist/
RUN useradd --create-home operator && mkdir runs keys && chown operator runs keys
USER operator
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
# Inside the container the server must listen on every address; compose.yaml publishes it on loopback only.
CMD ["python", "-m", "samanvay", "serve", "--host", "0.0.0.0"]
