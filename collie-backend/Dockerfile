FROM python:3.11-slim

# Install necessary packages including chromium and chromium-driver
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    unzip \
    chromium \
    chromium-driver \
    && rm -rf /var/lib/apt/lists/*

# Set the working directory
WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Render dynamically assigns a port via the PORT environment variable.
# We expose it and start gunicorn binding to it.
ENV PORT=10000
EXPOSE $PORT

# Start the gunicorn server
CMD gunicorn app:app --bind 0.0.0.0:$PORT
