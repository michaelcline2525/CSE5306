FROM python:3.11-slim

WORKDIR /app

COPY analyzer/requirements.txt /app/analyzer/requirements.txt
RUN pip install --no-cache-dir -r /app/analyzer/requirements.txt

COPY common/ /app/common/
COPY analyzer/app/ /app/analyzer/app/

EXPOSE 50055
ENV PYTHONUNBUFFERED=1
ENV ANALYZER_LISTEN_ADDR=0.0.0.0:50055

CMD ["python", "-m", "analyzer.app.server"]