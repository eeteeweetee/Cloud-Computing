FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --uid 10001 --create-home piazza \
    && mkdir /data && chown 10001:10001 /data
COPY *.py ./
COPY routers/ ./routers/
ARG VERSION=1.0.0
ENV APP_VERSION=${VERSION} DATABASE_URL=sqlite:////data/piazza.db PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
