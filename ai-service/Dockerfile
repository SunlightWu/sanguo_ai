FROM python:3.14-slim
WORKDIR /app
COPY ai-service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY ai-service/app /app/app
WORKDIR /app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
