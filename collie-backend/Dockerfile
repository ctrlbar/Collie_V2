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

# One worker process with 8 threads: AI calls mostly wait on the network, so
# threads let other students' requests run meanwhile. One process keeps the
# in-memory rate limits accurate. --timeout must exceed the AI time limit
# (OPENAI_TIMEOUT_SECONDS x (1 + OPENAI_MAX_RETRIES) = 40s by default).
CMD gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 60 --graceful-timeout 30
