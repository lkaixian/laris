FROM node:24-slim AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
# for .php pages of a business's own home page (enterprise/laris.sh site php on)
ARG SITE_PHP=
RUN if [ -n "$SITE_PHP" ]; then apt-get update && apt-get install -y --no-install-recommends php-cgi && rm -rf /var/lib/apt/lists/*; fi
WORKDIR /app
COPY requirements.txt .
# pip is not needed after this, and the libraries bundled inside it are flagged by the image scan
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y pip
COPY . .
COPY --from=web /web/dist web/dist
USER nobody
EXPOSE 5000
# one worker: the scheduler and the sign-in throttles live in the process
CMD ["python", "-m", "uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "5000", "--workers", "1"]
