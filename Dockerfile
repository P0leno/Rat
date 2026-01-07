FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
# apt-get update: updates the package lists
# apt-get install: installs gcc (for compiling), libpq-dev (for asyncpg), ffmpeg (for media)
# rm -rf /var/lib/apt/lists/*: REMOVES the package lists downloaded by 'update' to save space in the final image
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy ONLY server requirements
COPY bot/requirements.txt .

# Install dependencies (no need to filter anymore!)
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV DB_HOST=postgres
ENV REDIS_HOST=redis

# Run the bot
CMD ["python", "bot.py"]
