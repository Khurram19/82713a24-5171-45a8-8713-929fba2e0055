#!/bin/bash

# Scheduler startup script that ensures database schema is created,
# runs the energy pipeline once, then starts cron

echo "Starting up scheduler container..."

# Function to ensure database schema exists
ensure_database_schema() {
    echo "Ensuring database schema is created..."
    
    python -c "
import sys
sys.path.append('/app')
try:
    from src.database.handler import EurostatDatabase
    from src.config.settings import Config
    
    # Get database config
    db_config = Config.get_database_config()
    print(f'Connecting to database at {db_config[\"host\"]}:{db_config[\"port\"]}')
    
    # Initialize database handler
    db = EurostatDatabase(db_config)
    
    # Create schema if it doesn't exist
    print('Creating/updating database schema...')
    db.create_schema()
    
    print('✅ Database schema is ready!')
    
except Exception as e:
    print(f'❌ Failed to create database schema: {e}')
    raise
"
    
    if [ $? -eq 0 ]; then
        echo "✅ Database schema confirmed!"
        return 0
    else
        echo "❌ Failed to ensure database schema"
        return 1
    fi
}

# Ensure database schema exists first
if ! ensure_database_schema; then
    echo "💥 Failed to initialize database schema. Exiting."
    exit 1
fi

echo "🔄 Running initial energy pipeline to populate database..."

# Run the energy pipeline immediately on startup
cd /app
python main.py

# Check if the pipeline ran successfully
if [ $? -eq 0 ]; then
    echo "✅ Initial energy pipeline completed successfully!"
else
    echo "⚠️ Warning: Initial energy pipeline had errors, but continuing with cron..."
fi

echo "⏰ Starting cron daemon for scheduled runs..."
# Start cron in the foreground
exec cron -f
