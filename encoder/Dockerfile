FROM python:3.11-slim

WORKDIR /app

COPY encoder/requirements.txt /app/encoder/requirements.txt
RUN pip install --no-cache-dir -r /app/encoder/requirements.txt

COPY common/ /app/common/
COPY encoder/app/ /app/encoder/app/

EXPOSE 50052
ENV PYTHONUNBUFFERED=1
ENV ENCODER_LISTEN_ADDR=0.0.0.0:50052

CMD ["python", "-m", "encoder.app.server"]