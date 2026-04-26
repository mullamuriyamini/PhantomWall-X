FROM python:3.11-slim

# Create non-root user (VERY IMPORTANT)
RUN useradd -m honeypot

WORKDIR /app

# Copy files
COPY server.py .
COPY host_key.pem .
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Switch to non-root user
USER honeypot

# Expose SSH honeypot port
EXPOSE 2222

# Run honeypot
CMD ["python", "server.py"]
