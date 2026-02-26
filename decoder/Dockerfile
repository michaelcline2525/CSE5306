FROM python:3.11-slim

WORKDIR /app

COPY decoder/requirements.txt /app/decoder/requirements.txt
RUN pip install --no-cache-dir -r /app/decoder/requirements.txt

COPY common/ /app/common/
COPY decoder/app/ /app/decoder/app/

EXPOSE 50054
ENV PYTHONUNBUFFERED=1
ENV DECODER_LISTEN_ADDR=0.0.0.0:50054

CMD ["python", "-m", "decoder.app.server"]