# ── Stage: Python base ─────────────────────────────────────────────────────────
FROM python:3.12-slim

# Keeps Python output unbuffered (good for Docker logs)
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install OS-level deps needed by some Python packages (cffi, cryptography)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project source
COPY . .

# Apply DB migrations and collect static files at build time
RUN python manage.py migrate --no-input

EXPOSE 8000

# Use Daphne (ASGI) directly for production-grade async support
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
