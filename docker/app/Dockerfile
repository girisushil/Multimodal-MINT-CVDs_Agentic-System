FROM python:3.10-slim

# Install system dependencies (required for psycopg2)
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ /src/
COPY tests/ /tests/

# Set python path
ENV PYTHONPATH=/app

CMD ["python", "src/main.py"]