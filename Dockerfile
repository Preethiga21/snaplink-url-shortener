# Use official Python image
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
ENV PORT=5000
ENV DATABASE_PATH=/app/data.db
ENV PYTHONUNBUFFERED=1

EXPOSE 5000
# Use gunicorn for production-like serving
CMD ["gunicorn", "-w", "3", "-b", "0.0.0.0:5000", "app:app"]
