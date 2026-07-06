FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY hermes_brain_api ./hermes_brain_api
CMD ["uvicorn", "hermes_brain_api.main:app", "--host", "0.0.0.0", "--port", "9715"]
