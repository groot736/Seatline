FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY service.py postgres.py booking.py ./
COPY web ./web
USER 10001
CMD ["sh","-c","exec gunicorn --workers 2 --threads 4 --bind 0.0.0.0:${PORT:-8090} service:app"]
