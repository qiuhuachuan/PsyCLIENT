FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PSYCLIENT_DB=/app/out/sessions.sqlite3

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py PsyCLIENT.py llm_api.py index.htm ./
COPY static/ ./static/
COPY client_profile/ ./client_profile/
COPY conv_trajectory/ ./conv_trajectory/

RUN groupadd --gid 1000 psyclient \
    && useradd --uid 1000 --gid psyclient --no-create-home psyclient \
    && mkdir -p /app/out \
    && chown psyclient:psyclient /app/out
USER psyclient

EXPOSE 7007
HEALTHCHECK --interval=5s --timeout=5s --start-period=15s --retries=6 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7007/api/config', timeout=3).read()"]

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7007"]
