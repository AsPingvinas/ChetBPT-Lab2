# Dockerfile for the Problem Solver web container.
# Builds a slim Python 3.12 image that runs FastAPI with uvicorn.

FROM python:3.12-slim

# Install system dependencies (none beyond what Python needs)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user for security
RUN useradd --create-home appuser

# Set working directory
WORKDIR /app

# Copy requirements first for caching
COPY requirements.txt .

# Install only runtime dependencies (no dev tools)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Preserve the package layout expected by the application imports.
COPY app/ ./web/app/
COPY static/ ./web/static/

# Default environment variables (can be overridden at runtime via .env)
ENV LLM_BASE_URL=http://llm:8080 \
    MODEL_FILE=SmolLM2-1.7B-Instruct-Q4_K_M.gguf \
    MAX_INPUT_CHARS=400 \
    MAX_NEW_TOKENS=160 \
    TEMPERATURE=0.8 \
    TOP_P=0.9 \
    REPEAT_PENALTY=1.1 \
    RATE_LIMIT_PER_MIN=10 \
    HALL_MAX_ITEMS=20 \
    LOG_REQUESTS=false

# Install application in editable mode for development,
# but will use compiled bytecode in production
# Expose the port the app runs on
EXPOSE 8000

# Run the app with uvicorn
# - Host bound to 0.0.0.0 so it's accessible from outside the container
# - Workers set to 1 for simplicity (the app uses asyncio internally)
CMD ["uvicorn", "web.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
