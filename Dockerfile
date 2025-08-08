# 1. Use an official lightweight Python image
FROM python:3.10-slim

# 2. Set the working directory inside the container
WORKDIR /app

# 3. Install system dependencies
RUN apt-get update && apt-get install -y \
    cron \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# 4. Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 5. Copy cron configuration
COPY scheduler-cron /etc/cron.d/scheduler-cron
RUN chmod 0644 /etc/cron.d/scheduler-cron && \
    crontab /etc/cron.d/scheduler-cron

# 6. Copy startup scripts and set permissions
COPY startup.sh app_startup.sh ./
RUN chmod +x startup.sh app_startup.sh

# 7. Copy application code
COPY . .

# 8. Create output directory with proper permissions
RUN mkdir -p /app/output && \
    chmod 755 /app/output

# 9. Expose the Streamlit port
EXPOSE 8501

# 10. Default command
CMD ["/app/startup.sh"]