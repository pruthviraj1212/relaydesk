FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY server.py retrieval.py test_server.py ./
COPY static ./static
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production DB=/data/relay.db
USER 10001:10001
RUN python -m unittest
EXPOSE 8101
HEALTHCHECK --interval=30s --timeout=5s CMD ["python","-c","import urllib.request;urllib.request.urlopen('http://127.0.0.1:8101/healthz', timeout=3)"]
CMD ["python","server.py"]
