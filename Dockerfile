FROM python:3.12-alpine

LABEL maintainer="artemmurtazin27@gmail.com"

# Don't write .pyc files and don't buffer stdout/stderr (logs show up at once)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first so this layer is cached until requirements change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Run the application as an unprivileged user
RUN adduser -D -H appuser
USER appuser

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
