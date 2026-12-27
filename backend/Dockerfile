FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt requirements.lock ./
# The lock file constrains versions. Development tools listed in it are not installed.
RUN pip install --no-cache-dir -r requirements.txt -c requirements.lock
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
RUN useradd --system --no-create-home more360
USER more360
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
