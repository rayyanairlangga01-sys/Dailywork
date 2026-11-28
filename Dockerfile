FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
RUN groupadd --system dailywork && useradd --system --gid dailywork --home-dir /app dailywork
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=dailywork:dailywork . .
RUN mkdir -p /app/data/uploads && chown -R dailywork:dailywork /app/data
USER dailywork
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/ready', timeout=3)" || exit 1
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
