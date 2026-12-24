FROM python:3.14-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# We use one process, so all requests share the trips in memory and the limit of one request a second.
# "nobody" is a user without special rights.
CMD ["gunicorn", "config.wsgi", "--bind=0.0.0.0:8000", "--threads=8", "--user=nobody", "--group=nogroup"]
