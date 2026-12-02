FROM node:22-alpine AS web
WORKDIR /w/web
COPY web/package.json web/package-lock.json ./
COPY web/user/package.json user/
COPY web/admin/package.json admin/
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ .
COPY ["docs/CMO 백엔드 API 명세서.json", "/app/cmo.openapi.json"]
COPY --from=web /w/web/user/dist ./static/user
COPY --from=web /w/web/admin/dist ./static/admin

# 클러스터는 root 컨테이너를 권장하지 않는다 — 고정 UID 로 실행
RUN useradd -u 10001 -m appuser
USER 10001

EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
