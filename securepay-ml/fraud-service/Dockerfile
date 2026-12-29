# Build with the repository root as the context.
FROM python:3.12-slim
WORKDIR /service
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY fraud-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY fraud-service/*.py .
COPY securepay-ml/src/ ./mlcore/
COPY securepay-ml/models/ /models/
ENV ML_CODE_DIR=/service/mlcore RISK_MODEL_PATH=/models/selected.joblib
USER 10001
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
