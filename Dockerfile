FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /app/
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install gunicorn

COPY . /app/

COPY run_django.sh /app/
RUN chmod +x /app/run_django.sh

ENTRYPOINT ["/app/run_django.sh"]

