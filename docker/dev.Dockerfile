# 내 PC 전용 개발 이미지. 저장소를 /repo 에 마운트해서 쓴다 (docker-compose.yml)
FROM python:3.12-slim
WORKDIR /repo
COPY app/requirements.txt app/requirements.txt
COPY requirements-dev.txt requirements-dev.txt
RUN pip install --no-cache-dir -r requirements-dev.txt
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
EXPOSE 8080
