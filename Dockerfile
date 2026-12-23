FROM node:22-alpine AS ui
WORKDIR /src
COPY package*.json ./
RUN npm ci
COPY web web
COPY index.html tsconfig.json postcss.config.cjs vite.config.ts ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m bench && mkdir /data && chown bench /data
COPY bench bench
COPY migrations migrations
COPY alembic.ini sample.json bilingual100.json hard100.json ./
COPY --from=ui /src/dist dist
USER bench
CMD ["sh","-c","alembic upgrade head && exec uvicorn bench.api:app --host 0.0.0.0 --port 8000"]
