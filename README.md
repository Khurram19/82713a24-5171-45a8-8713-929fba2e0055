# Eurostat Energy Data Pipeline & Analytics Dashboard

A comprehensive data engineering solution for collecting, processing, storing, and analyzing European energy statistics from Eurostat API. The system features a robust ETL pipeline with automated scheduling, a normalized PostgreSQL database, and an interactive Streamlit dashboard for data exploration and analytics.

## System Architecture

### Core Components

**Data Pipeline (`src/pipeline/runner.py`)**

- Orchestrates the complete ETL process
- Fetches data from Eurostat REST API
- Implements normalized database storage
- Provides comprehensive execution logging
- Supports configurable dataset filters

**API Client (`src/api/client.py`)**

- Professional REST client for Eurostat API
- Handles complex JSON response processing
- Implements dimensional data flattening
- Supports multiple dataset formats
- Built-in retry mechanisms and error handling

**Database Handler (`src/database/handler.py`)**

- Normalized PostgreSQL schema implementation
- Referential integrity with foreign key constraints
- Dynamic reference table population
- UPSERT operations for data consistency
- Performance-optimized indexing strategy

**Analytics Engine (`src/analytics/analyzer.py`)**

- Advanced statistical analysis functions
- Time series trend analysis with R-squared calculations
- Growth rate computation and volatility metrics
- Anomaly detection using Z-score methodology
- Energy efficiency metrics calculation

**Dashboard (`advanced_analytics.py`)**

- Interactive Streamlit web application
- Real-time data visualization with Plotly
- Multi-tab interface for different analysis views
- Pipeline execution monitoring
- System health diagnostics

## Database Schema

### Normalized Data Model

**Reference Tables (Master Data)**

```sql
- geo_entities (Geographic entities - countries/regions)
- energy_balance_codes (Energy balance types)
- energy_product_codes (Energy products - SIEC classification)
- unit_codes (Units of measurement)
- frequency_codes (Data frequency indicators)
- datasets (Dataset metadata and descriptions)
```

**Fact Tables**

```sql
- energy_statistics (Main fact table with foreign key references)
- pipeline_execution_logs (Operational monitoring data)
```

**Views**

```sql
- energy_data_with_labels (Denormalized view for easy querying)
- energy_summary_by_country (Pre-aggregated country statistics)
```

### Schema Features

- Third Normal Form (3NF) compliance
- Foreign key constraints ensuring referential integrity
- Composite unique constraints preventing data duplication
- Performance indexes on frequently queried columns
- Automatic timestamp tracking for audit trails

## Configuration Management

### Environment-Based Configuration (`src/config/settings.py`)

**Database Configuration**

- Environment-specific host resolution (localhost vs Docker service)
- Configurable connection parameters via environment variables
- Automatic database creation if non-existent
- Health check integration

**API Configuration**

- Configurable base URLs and endpoints
- Timeout and retry parameters
- Request headers and user agent customization

**Pipeline Configuration**

- Flexible dataset selection via environment variables
- Filter parameter parsing for API requests
- Output directory and file saving preferences
- Batch processing parameters

**Dynamic Dataset Configuration**

```bash
DATASET_CODES=nrg_cb_e,ten00124
NRG_CB_E_NAME="Energy Balance - Complete"
NRG_CB_E_FILTERS="geo=AL,AT,BE&time=2020,2021,2022"
```

## Containerization & Orchestration

### Docker Compose Architecture

```yaml
services:
  db: PostgreSQL 15-Alpine with health checks
  app: Streamlit dashboard with dependency management
  scheduler: Automated pipeline execution with cron scheduling
```

### Container Features

- Multi-stage container builds for optimized image sizes
- Health check integration ensuring service readiness
- Volume persistence for PostgreSQL data
- Environment variable injection for configuration
- Automatic service dependency resolution

### Scheduling System

- Cron-based automated execution (hourly by default)
- Startup scripts ensuring database schema initialization
- Pipeline execution logging to container stdout
- Error handling and recovery mechanisms

## API Integration

### Eurostat REST API Client

- Base URL: `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data`
- Metadata URL: `https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT`
- Response format: JSON with dimensional data structure
- Support for complex filtering parameters

### Data Processing Features

- Multi-dimensional index flattening
- Dynamic dimension parsing and label extraction
- Code-to-label mapping for human-readable data
- Null value handling and data type conversion
- Response size optimization and compression

## Analytics Capabilities

### Statistical Functions

- **Trend Analysis**: Linear regression with R-squared correlation metrics
- **Growth Rate Calculation**: Year-over-year percentage changes with volatility measures
- **Anomaly Detection**: Z-score based outlier identification with configurable thresholds
- **Forecasting**: Linear extrapolation with confidence intervals
- **Efficiency Metrics**: Production-to-consumption ratios and self-sufficiency calculations

### Visualization Components

- Interactive time series charts with Plotly
- Multi-country comparison visualizations
- Anomaly highlighting with scatter plots
- Forecast projections with confidence bands
- Summary statistics and performance metrics

## Development Structure

### Package Organization

```
src/
├── config/         # Configuration management
├── api/           # External API integration
├── database/      # Database operations and schema
├── pipeline/      # ETL pipeline orchestration
├── analytics/     # Statistical analysis functions
└── utils/         # Utility functions and helpers
```

### Entry Points

- `main.py`: Pipeline execution entry point
- `advanced_analytics.py`: Dashboard application
- `dashboard.py`: Simplified analytics runner
- `energy_pipeline.py`: Backward compatibility wrapper

## Deployment & Operations

### Docker Deployment

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Scale services
docker-compose up --scale scheduler=2
```

### Manual Pipeline Execution

```bash
# Local development
python main.py

# Container execution
docker exec -it data_scheduler python main.py
```

### Environment Variables

```bash
# Database Configuration
DB_HOST_LOCAL=localhost
DB_HOST_PROD=db
DB_NAME=eurostat_energy_db
DB_USER=postgres
DB_PASSWORD=postgres
DB_PORT=5432

# API Configuration
EUROSTAT_API_URL=https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data
API_TIMEOUT=60
API_RETRY_ATTEMPTS=3

# Pipeline Configuration
DATASET_CODES=nrg_cb_e,ten00124
SAVE_FILES=true
OUTPUT_DIR=./output/
BATCH_SIZE=1000

# Application Configuration
ENVIRONMENT=prod
```

## Data Models

### API Response Structure

- Multidimensional JSON with dimension metadata
- Value arrays with flat indexing
- Category labels and code mappings
- Time series data with period identifiers

### Database Storage

- Normalized fact-dimension model
- Foreign key relationships maintaining referential integrity
- Indexed columns for optimal query performance
- Audit trails with created/updated timestamps

### DataFrame Structure

```python
Columns: [
    'dataset', 'geo_code', 'geo_label', 'time_code', 'time_label',
    'unit_code', 'unit_label', 'nrg_bal_code', 'nrg_bal_label',
    'siec_code', 'siec_label', 'freq_code', 'freq_label', 'value'
]
```

## Performance Optimizations

### Database Indexes

- Composite indexes on frequently joined columns
- Covering indexes for common query patterns
- Partial indexes for non-null value filtering
- Performance monitoring with query execution plans

### API Optimization

- Connection pooling and session reuse
- Response compression and streaming
- Intelligent retry mechanisms with exponential backoff
- Rate limiting compliance

### Memory Management

- Chunked data processing for large datasets
- Generator patterns for memory-efficient iteration
- Context managers for resource cleanup
- Garbage collection optimization

## Monitoring & Logging

### Pipeline Execution Logs

- Detailed execution metrics stored in database
- Success/failure tracking with error messages
- Performance statistics including response times
- Filter parameter logging for audit trails

### System Diagnostics

- Database connection health monitoring
- Table row counts and data freshness metrics
- API response time tracking
- Container resource utilization

### Dashboard Monitoring

- Real-time pipeline status indicators
- Historical execution trend analysis
- Error rate monitoring and alerting
- Data quality metrics and validation

## File Structure

### Configuration Files

- `docker-compose.yml`: Service orchestration
- `Dockerfile`: Container build instructions
- `requirements.txt`: Python dependencies
- `scheduler-cron`: Automated execution schedule
- `.env`: Environment variable configuration

### Startup Scripts

- `startup.sh`: Scheduler container initialization
- `app_startup.sh`: Dashboard application startup
- Database schema validation and creation

### Output Files

- `output/`: Generated CSV and JSON data files
- Timestamped file naming for version tracking
- Raw API responses and processed DataFrames

## Technical Dependencies

### Core Technologies

- **Python 3.10**: Runtime environment
- **PostgreSQL 15**: Database engine
- **Streamlit 1.48+**: Web dashboard framework
- **Plotly 5.15+**: Interactive visualization library
- **Pandas 2.0+**: Data manipulation and analysis
- **psycopg2-binary 2.9+**: PostgreSQL adapter
- **python-dotenv 1.0+**: Environment variable management

### Infrastructure

- **Docker & Docker Compose**: Containerization
- **Alpine Linux**: Lightweight container base
- **Cron**: Task scheduling
- **Bash**: Shell scripting

This system provides a production-ready solution for European energy data analysis with automated data collection, robust storage, and comprehensive analytics capabilities.
