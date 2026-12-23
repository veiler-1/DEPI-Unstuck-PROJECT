FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 ENVIRONMENT=production
WORKDIR /app
COPY Scraping/scraper/Scrapers/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY Scraping/scraper/Scrapers/ ./
RUN mkdir -p output && useradd --create-home appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/status', timeout=4)" || exit 1
CMD ["sh","-c","uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
