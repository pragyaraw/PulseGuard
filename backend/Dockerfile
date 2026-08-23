FROM python:3.12-slim

WORKDIR /app

# psycopg2-binary ships a prebuilt wheel with libpq statically linked, so no
# apt-get / gcc / libpq-dev is needed here. Deliberately avoiding apt-get in
# this Dockerfile entirely -- it also sidesteps python:3.12-slim's Debian
# repo occasionally failing to fetch ("InRelease is no longer signed") on
# some networks, which isn't something we can fix from inside a Dockerfile
# anyway.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Python-based healthcheck instead of curl, since we're not installing curl anymore.
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
