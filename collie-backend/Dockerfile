FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code and the prebuilt college data (data/colleges.json).
# The data pipeline and its browser are not part of the server image.
COPY . .

# Render assigns the port through the PORT environment variable.
ENV PORT=10000
EXPOSE $PORT

CMD gunicorn app:app --bind 0.0.0.0:$PORT
