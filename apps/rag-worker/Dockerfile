FROM python:3.12-slim
WORKDIR /worker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY rag_worker ./rag_worker
CMD ["python", "-m", "rag_worker.indexing_job"]
