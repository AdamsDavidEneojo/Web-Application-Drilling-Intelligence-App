FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY main.py config.py schemas.py logger.py model_loader.py predict_service.py ./
COPY production_service.py train_production_model.py ./
COPY data ./data
RUN python train_production_model.py
COPY static ./static
COPY copilot_retrieval.py ./
COPY knowledge ./knowledge
EXPOSE 10000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:' + os.getenv('PORT', '10000') + '/health/live', timeout=5)" || exit 1

# Run
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000}"]
