#!/bin/bash

# App startup script - simplified since database setup is handled by scheduler
# and Docker Compose health checks ensure database is ready

echo "🚀 Starting Streamlit application..."
echo "Database should be ready (health check passed) and schema created by scheduler service"

# Start Streamlit directly
exec streamlit run advanced_analytics.py --server.port 8501 --server.address 0.0.0.0
