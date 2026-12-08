FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# One maths thread: small hosting plans get a fraction of a CPU, and numpy / BLAS
# starting a thread per visible core makes scikit-learn far slower, not faster.
ENV OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Fit the spending-persona model once here, so the server only loads it.
RUN python -m app.analytics.personas

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Apply migrations, then start the API.
# Hosting platforms (e.g. Render) tell the app which port to use via $PORT.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
