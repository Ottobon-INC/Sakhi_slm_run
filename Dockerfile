# Use official Python slim image for smaller size
FROM python:3.11-slim

# Set working directory inside the container
WORKDIR /app

# Copy requirements first (for Docker layer caching)
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY slm_server.py .

# Expose the port the app runs on
EXPOSE 5000

# Run the server
CMD ["python", "slm_server.py"]
