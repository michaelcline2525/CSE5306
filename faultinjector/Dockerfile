FROM python:3.11-slim

WORKDIR /app

COPY faultinjector/requirements.txt /app/faultinjector/requirements.txt
RUN pip install --no-cache-dir -r /app/faultinjector/requirements.txt

COPY common/ /app/common/
COPY faultinjector/app/ /app/faultinjector/app/

EXPOSE 50053
ENV PYTHONUNBUFFERED=1
ENV FAULTINJECTOR_LISTEN_ADDR=0.0.0.0:50053

CMD ["python", "-m", "faultinjector.app.server"]