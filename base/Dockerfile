FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
USER 65534:65534
CMD ["sh","-c","exec uvicorn app.$SERVICE:api --host 0.0.0.0 --port 8000"]
