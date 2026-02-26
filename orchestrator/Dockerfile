FROM python:3.11-slim

WORKDIR /app

# Install runtime deps
COPY orchestrator/requirements.txt /app/orchestrator/requirements.txt
RUN pip install --no-cache-dir -r /app/orchestrator/requirements.txt

# Copy shared stubs
COPY common/ /app/common/

# Copy orchestrator code
COPY orchestrator/app/ /app/orchestrator/app/

# Copy stage logic code for mono mode imports
# (Copy full service dirs so Python package discovery is consistent)
COPY bitgen/ /app/bitgen/
COPY encoder/ /app/encoder/
COPY faultinjector/ /app/faultinjector/
COPY decoder/ /app/decoder/
COPY analyzer/ /app/analyzer/

# Make sure /app is on module search path
ENV PYTHONPATH=/app

EXPOSE 50050
ENV ORCH_LISTEN_ADDR=0.0.0.0:50050

CMD ["python", "-m", "orchestrator.app.server"]