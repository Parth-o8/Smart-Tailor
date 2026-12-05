FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install build deps and runtime deps
ENV PYTHONUNBUFFERED=1

# Copy requirements first to leverage caching
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . /app

# Create uploads folder (app expects this)
RUN mkdir -p static/uploads/work

# Expose port
EXPOSE 5000

# Use PORT env if provided by host (default 5000)
ENV PORT 5000

# Run with gunicorn
CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:5000", "--workers", "3"]
