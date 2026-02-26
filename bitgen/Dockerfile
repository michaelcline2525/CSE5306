FROM python:3.11-slim

WORKDIR /app

COPY bitgen/requirements.txt /app/bitgen/requirements.txt
RUN pip install --no-cache-dir -r /app/bitgen/requirements.txt

COPY common/ /app/common/
COPY bitgen/app/ /app/bitgen/app/

EXPOSE 50051
ENV BITGEN_LISTEN_ADDR=0.0.0.0:50051

CMD ["python", "-m", "bitgen.app.server"]