"""
PostgreSQL Database Handler for Eurostat Energy Data
Handles all database operations including schema creation and data insertion
"""

import psycopg2
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
import json
from datetime import datetime
from contextlib import contextmanager


class EurostatDatabase:
    """Professional PostgreSQL database handler for Eurostat energy data."""
    
    def __init__(self, connection_params: Dict[str, str]):
        """
        Initialize database connection.
        
        Args:
            connection_params: Dict with keys: host, database, user, password, port
        """
        self.connection_params = connection_params
        self.target_database = connection_params['database']
        
        # Create database if it doesn't exist
        self._ensure_database_exists()
        
        # Test connection to the target database
        self._test_connection()
    
    def _ensure_database_exists(self) -> None:
        """Create the target database if it doesn't exist."""
        # Connect to the default 'postgres' database to create our target database
        temp_params = self.connection_params.copy()
        temp_params['database'] = 'postgres'  # Connect to default database
        
        try:
            # Use a direct connection without context manager for CREATE DATABASE
            conn = psycopg2.connect(**temp_params)
            conn.autocommit = True  # Need autocommit for CREATE DATABASE
            
            try:
                cursor = conn.cursor()
                
                # Check if database exists
                cursor.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s",
                    (self.target_database,)
                )
                
                if not cursor.fetchone():
                    # Database doesn't exist, create it
                    cursor.execute(f'CREATE DATABASE "{self.target_database}"')
                    print(f"[OK] Created database: {self.target_database}")
                else:
                    print(f"[OK] Database exists: {self.target_database}")
                    
                cursor.close()
            finally:
                conn.close()
                        
        except Exception as e:
            print(f"Warning: Could not create database {self.target_database}: {e}")
            print("Please create the database manually or check permissions.")
            print(f"Command: CREATE DATABASE \"{self.target_database}\";")
            # Don't raise here - let it try to connect anyway in case DB exists
    
    def _test_connection(self) -> None:
        """Test database connection."""
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT version();")
                    version = cursor.fetchone()[0]
                    print(f"[OK] Connected to PostgreSQL: {version}")
        except Exception as e:
            print(f"[ERROR] Failed to connect to database '{self.target_database}'")
            print("Possible solutions:")
            print(f"1. Create database manually: CREATE DATABASE \"{self.target_database}\";")
            print("2. Run the create_database.py script")
            print("3. Check if PostgreSQL is running")
            print("4. Verify connection parameters in .env file")
            raise ConnectionError(f"Failed to connect to database: {e}")
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = psycopg2.connect(**self.connection_params)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def create_schema(self) -> None:
        """Create normalized database schema with proper referential integrity."""
        schema_sql = """
        -- Reference/Lookup Tables (Master Data)
        
        -- Geographic entities
        CREATE TABLE IF NOT EXISTS geo_entities (
            geo_code VARCHAR(10) PRIMARY KEY,
            geo_name VARCHAR(200) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Energy balance codes
        CREATE TABLE IF NOT EXISTS energy_balance_codes (
            nrg_bal_code VARCHAR(50) PRIMARY KEY,
            nrg_bal_name VARCHAR(500) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Energy product codes (SIEC)
        CREATE TABLE IF NOT EXISTS energy_product_codes (
            siec_code VARCHAR(50) PRIMARY KEY,
            siec_name VARCHAR(500) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Units of measure
        CREATE TABLE IF NOT EXISTS unit_codes (
            unit_code VARCHAR(20) PRIMARY KEY,
            unit_name VARCHAR(200) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Frequency codes
        CREATE TABLE IF NOT EXISTS frequency_codes (
            freq_code VARCHAR(10) PRIMARY KEY,
            freq_name VARCHAR(100) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Datasets
        CREATE TABLE IF NOT EXISTS datasets (
            dataset_code VARCHAR(50) PRIMARY KEY,
            dataset_name VARCHAR(500) NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Main Fact Table (Normalized) - ONLY codes and values
        CREATE TABLE IF NOT EXISTS energy_statistics (
            id SERIAL PRIMARY KEY,
            dataset_code VARCHAR(50) NOT NULL REFERENCES datasets(dataset_code),
            geo_code VARCHAR(10) REFERENCES geo_entities(geo_code),
            time_period VARCHAR(10) NOT NULL,
            unit_code VARCHAR(20) REFERENCES unit_codes(unit_code),
            nrg_bal_code VARCHAR(50) REFERENCES energy_balance_codes(nrg_bal_code),
            siec_code VARCHAR(50) REFERENCES energy_product_codes(siec_code),
            freq_code VARCHAR(10) REFERENCES frequency_codes(freq_code),
            value DECIMAL(15,3),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT unique_energy_record UNIQUE (
                dataset_code, geo_code, time_period, nrg_bal_code, 
                siec_code, unit_code, freq_code
            )
        );

        -- Pipeline execution logs (operational table)
        CREATE TABLE IF NOT EXISTS pipeline_execution_logs (
            log_id SERIAL PRIMARY KEY,
            dataset_code VARCHAR(50) NOT NULL,
            execution_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            filter_params JSONB,
            records_fetched INTEGER,
            records_processed INTEGER,
            success BOOLEAN,
            error_message TEXT,
            execution_time_ms INTEGER,
            raw_response_size_bytes INTEGER
        );
        """
        
        index_sql = """
        -- Performance indexes for fact table
        CREATE INDEX IF NOT EXISTS idx_energy_stats_dataset_geo_time 
            ON energy_statistics(dataset_code, geo_code, time_period);
        CREATE INDEX IF NOT EXISTS idx_energy_stats_nrg_bal 
            ON energy_statistics(nrg_bal_code);
        CREATE INDEX IF NOT EXISTS idx_energy_stats_time_period 
            ON energy_statistics(time_period);
        CREATE INDEX IF NOT EXISTS idx_energy_stats_geo_code 
            ON energy_statistics(geo_code);
        CREATE INDEX IF NOT EXISTS idx_energy_stats_value 
            ON energy_statistics(value) WHERE value IS NOT NULL;
        CREATE INDEX IF NOT EXISTS idx_pipeline_logs_dataset_timestamp 
            ON pipeline_execution_logs(dataset_code, execution_timestamp);
            
        -- Indexes for reference tables
        CREATE INDEX IF NOT EXISTS idx_geo_entities_name 
            ON geo_entities(geo_name);
        CREATE INDEX IF NOT EXISTS idx_energy_balance_name 
            ON energy_balance_codes(nrg_bal_name);
        """
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(schema_sql)
                    cursor.execute(index_sql)
                    print("[OK] Normalized database schema created successfully")
                    print("  - 6 reference tables for master data")
                    print("  - 1 fact table for energy statistics")
                    print("  - 1 operational table for pipeline logs")
                    
                    # Create helpful views
                    self._create_views(cursor)
                    
        except Exception as e:
            raise Exception(f"Failed to create normalized schema: {e}")
    
    def _create_views(self, cursor) -> None:
        """Create helpful views for easy querying of normalized data."""
        views_sql = """
        -- View: Energy data with all labels (replaces old denormalized table)
        CREATE OR REPLACE VIEW energy_data_with_labels AS
        SELECT 
            es.id,
            es.dataset_code,
            d.dataset_name,
            es.geo_code,
            ge.geo_name AS geo_label,
            es.time_period,
            es.time_period AS time_label,  -- Time is just the year
            es.unit_code,
            uc.unit_name AS unit_label,
            es.nrg_bal_code,
            ebc.nrg_bal_name AS nrg_bal_label,
            es.siec_code,
            epc.siec_name AS siec_label,
            es.freq_code,
            fc.freq_name AS freq_label,
            es.value,
            es.created_at,
            es.updated_at
        FROM energy_statistics es
        LEFT JOIN datasets d ON es.dataset_code = d.dataset_code
        LEFT JOIN geo_entities ge ON es.geo_code = ge.geo_code
        LEFT JOIN unit_codes uc ON es.unit_code = uc.unit_code
        LEFT JOIN energy_balance_codes ebc ON es.nrg_bal_code = ebc.nrg_bal_code
        LEFT JOIN energy_product_codes epc ON es.siec_code = epc.siec_code
        LEFT JOIN frequency_codes fc ON es.freq_code = fc.freq_code;
        
        -- View: Quick summary by country and year
        CREATE OR REPLACE VIEW energy_summary_by_country AS
        SELECT 
            es.geo_code,
            ge.geo_name,
            es.time_period,
            es.dataset_code,
            COUNT(*) as record_count,
            SUM(es.value) as total_value,
            uc.unit_name
        FROM energy_statistics es
        LEFT JOIN geo_entities ge ON es.geo_code = ge.geo_code
        LEFT JOIN unit_codes uc ON es.unit_code = uc.unit_code
        GROUP BY es.geo_code, ge.geo_name, es.time_period, es.dataset_code, uc.unit_name
        ORDER BY es.geo_code, es.time_period;
        """
        
        cursor.execute(views_sql)
        print("  - Created helpful views for easy data access")
    
    def insert_energy_data(self, df: pd.DataFrame, dataset_code: str, dataset_config: Dict) -> int:
        """Insert energy data using normalized schema with dynamic reference table population."""
        if df.empty:
            return 0
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    # 1. Insert dataset info
                    self._upsert_dataset(cursor, dataset_code, dataset_config)
                    
                    # 2. Extract and insert unique reference data
                    self._upsert_reference_data(cursor, df)
                    
                    # 3. Insert energy statistics (fact data)
                    records_inserted = self._insert_energy_statistics(cursor, df, dataset_code)
                    
                    print(f"[OK] Inserted {records_inserted} records for {dataset_code} (normalized)")
                    return records_inserted
                    
        except Exception as e:
            print(f"[ERROR] Error inserting normalized data for {dataset_code}: {e}")
            return 0
    
    def _upsert_dataset(self, cursor, dataset_code: str, dataset_config: Dict) -> None:
        """Insert or update dataset information."""
        cursor.execute("""
            INSERT INTO datasets (dataset_code, dataset_name, description) 
            VALUES (%s, %s, %s)
            ON CONFLICT (dataset_code) DO UPDATE SET
                dataset_name = EXCLUDED.dataset_name,
                description = EXCLUDED.description
        """, (
            dataset_code,
            dataset_config.get('name', f'Dataset {dataset_code}'),
            dataset_config.get('description', '')
        ))
    
    def _upsert_reference_data(self, cursor, df: pd.DataFrame) -> None:
        """Extract unique values from DataFrame and populate reference tables."""
        
        # Geographic entities
        geo_data = df[['geo_code', 'geo_label']].drop_duplicates()
        for _, row in geo_data.iterrows():
            if pd.notna(row['geo_code']) and pd.notna(row['geo_label']):
                cursor.execute("""
                    INSERT INTO geo_entities (geo_code, geo_name) 
                    VALUES (%s, %s)
                    ON CONFLICT (geo_code) DO UPDATE SET geo_name = EXCLUDED.geo_name
                """, (row['geo_code'], row['geo_label']))
        
        # Energy balance codes
        nrg_bal_data = df[['nrg_bal_code', 'nrg_bal_label']].drop_duplicates()
        for _, row in nrg_bal_data.iterrows():
            if pd.notna(row['nrg_bal_code']) and pd.notna(row['nrg_bal_label']):
                cursor.execute("""
                    INSERT INTO energy_balance_codes (nrg_bal_code, nrg_bal_name) 
                    VALUES (%s, %s)
                    ON CONFLICT (nrg_bal_code) DO UPDATE SET nrg_bal_name = EXCLUDED.nrg_bal_name
                """, (row['nrg_bal_code'], row['nrg_bal_label']))
        
        # Energy product codes (SIEC)
        siec_data = df[['siec_code', 'siec_label']].drop_duplicates()
        for _, row in siec_data.iterrows():
            if pd.notna(row['siec_code']) and pd.notna(row['siec_label']):
                cursor.execute("""
                    INSERT INTO energy_product_codes (siec_code, siec_name) 
                    VALUES (%s, %s)
                    ON CONFLICT (siec_code) DO UPDATE SET siec_name = EXCLUDED.siec_name
                """, (row['siec_code'], row['siec_label']))
        
        # Unit codes
        unit_data = df[['unit_code', 'unit_label']].drop_duplicates()
        for _, row in unit_data.iterrows():
            if pd.notna(row['unit_code']) and pd.notna(row['unit_label']):
                cursor.execute("""
                    INSERT INTO unit_codes (unit_code, unit_name) 
                    VALUES (%s, %s)
                    ON CONFLICT (unit_code) DO UPDATE SET unit_name = EXCLUDED.unit_name
                """, (row['unit_code'], row['unit_label']))
        
        # Frequency codes
        freq_data = df[['freq_code', 'freq_label']].drop_duplicates()
        for _, row in freq_data.iterrows():
            if pd.notna(row['freq_code']) and pd.notna(row['freq_label']):
                cursor.execute("""
                    INSERT INTO frequency_codes (freq_code, freq_name) 
                    VALUES (%s, %s)
                    ON CONFLICT (freq_code) DO UPDATE SET freq_name = EXCLUDED.freq_name
                """, (row['freq_code'], row['freq_label']))
    
    def _insert_energy_statistics(self, cursor, df: pd.DataFrame, dataset_code: str) -> int:
        """Insert energy statistics into the normalized fact table."""
        insert_sql = """
        INSERT INTO energy_statistics (
            dataset_code, geo_code, time_period, unit_code, nrg_bal_code, 
            siec_code, freq_code, value
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (dataset_code, geo_code, time_period, nrg_bal_code, siec_code, unit_code, freq_code)
        DO UPDATE SET 
            value = EXCLUDED.value,
            updated_at = CURRENT_TIMESTAMP;
        """
        
        records_inserted = 0
        for _, row in df.iterrows():
            cursor.execute(insert_sql, (
                dataset_code,
                row.get('geo_code'),
                row.get('time_code'),  # API returns 'time_code'
                row.get('unit_code'),
                row.get('nrg_bal_code'),
                row.get('siec_code'),
                row.get('freq_code'),
                row.get('value')
            ))
            records_inserted += 1
        
        return records_inserted
    
    def log_pipeline_execution(self, dataset_code: str, filter_params: Dict, 
                              records_fetched: int, records_processed: int, 
                              success: bool, error_message: str = None,
                              execution_time_ms: int = None,
                              raw_response_size: int = None) -> None:
        """Log pipeline execution in the normalized pipeline_execution_logs table."""
        insert_sql = """
        INSERT INTO pipeline_execution_logs (
            dataset_code, filter_params, records_fetched, records_processed,
            success, error_message, execution_time_ms, raw_response_size_bytes
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
        """
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(insert_sql, (
                        dataset_code,
                        json.dumps(filter_params) if filter_params else None,
                        records_fetched,
                        records_processed,
                        success,
                        error_message,
                        execution_time_ms,
                        raw_response_size
                    ))
        except Exception as e:
            print(f"Warning: Failed to log pipeline execution: {e}")
    
    def get_data_summary(self) -> Dict[str, Any]:
        """Get summary of stored energy data from normalized schema."""
        summary_sql = """
        SELECT 
            es.dataset_code,
            COUNT(*) as record_count,
            MIN(es.time_period) as earliest_year,
            MAX(es.time_period) as latest_year,
            COUNT(DISTINCT es.geo_code) as country_count,
            COUNT(DISTINCT es.nrg_bal_code) as balance_code_count
        FROM energy_statistics es
        GROUP BY es.dataset_code
        ORDER BY es.dataset_code;
        """
        
        reference_tables_sql = """
        SELECT 
            'geo_entities' as table_name,
            COUNT(*) as count
        FROM geo_entities
        UNION ALL
        SELECT 'energy_balance_codes', COUNT(*) FROM energy_balance_codes
        UNION ALL 
        SELECT 'energy_product_codes', COUNT(*) FROM energy_product_codes
        UNION ALL
        SELECT 'unit_codes', COUNT(*) FROM unit_codes
        UNION ALL
        SELECT 'frequency_codes', COUNT(*) FROM frequency_codes
        UNION ALL
        SELECT 'datasets', COUNT(*) FROM datasets;
        """
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    # Get main statistics
                    cursor.execute(summary_sql)
                    results = cursor.fetchall()
                    
                    summary = {}
                    for row in results:
                        summary[row[0]] = {
                            'record_count': row[1],
                            'earliest_year': row[2],
                            'latest_year': row[3],
                            'country_count': row[4],
                            'balance_code_count': row[5]
                        }
                    
                    # Get reference table counts
                    cursor.execute(reference_tables_sql)
                    ref_results = cursor.fetchall()
                    
                    reference_counts = {}
                    for row in ref_results:
                        reference_counts[row[0]] = row[1]
                    
                    # Add reference table info to summary
                    summary['_reference_tables'] = reference_counts
                    summary['_schema_type'] = 'normalized'
                    
                    return summary
        except Exception as e:
            print(f"Error getting normalized summary: {e}")
            return {}
    
    def get_sample_queries(self) -> Dict[str, str]:
        """Get sample queries for the normalized database."""
        return {
            "energy_data_with_labels": """
                -- Query energy data with all labels (easy to read)
                SELECT geo_label, time_period, value, unit_label, nrg_bal_label
                FROM energy_data_with_labels 
                WHERE dataset_code = 'nrg_cb_e' AND geo_code = 'AL'
                ORDER BY time_period;
            """,
            "fast_aggregation": """
                -- Fast aggregation (uses codes only - no JOINs)
                SELECT geo_code, COUNT(*), SUM(value)
                FROM energy_statistics 
                WHERE dataset_code = 'ten00124'
                GROUP BY geo_code;
            """,
            "country_summary": """
                -- Use the pre-built summary view
                SELECT * FROM energy_summary_by_country 
                WHERE geo_code IN ('AL', 'AT', 'DE')
                ORDER BY geo_code, time_period;
            """,
            "reference_data": """
                -- Check what reference data we have
                SELECT 'Countries' as type, COUNT(*) as count FROM geo_entities
                UNION ALL
                SELECT 'Energy Balances', COUNT(*) FROM energy_balance_codes
                UNION ALL  
                SELECT 'Energy Products', COUNT(*) FROM energy_product_codes
                UNION ALL
                SELECT 'Units', COUNT(*) FROM unit_codes;
            """
        }

    def get_logs_summary_stats(self) -> Dict[str, Any]:
        """Get summary statistics for pipeline execution logs."""
        stats_sql = """
        SELECT 
            COUNT(*) as total_executions,
            SUM(CASE WHEN success = true THEN 1 ELSE 0 END) as successful_executions,
            SUM(CASE WHEN success = false THEN 1 ELSE 0 END) as failed_executions,
            AVG(execution_time_ms) as avg_execution_time_ms,
            AVG(records_processed) as avg_records_processed,
            AVG(raw_response_size_bytes) as avg_response_size_bytes,
            COUNT(DISTINCT dataset_code) as unique_datasets,
            MAX(execution_timestamp) as last_execution,
            MIN(execution_timestamp) as first_execution
        FROM pipeline_execution_logs
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(stats_sql)
                    row = cursor.fetchone()
                    
                    return {
                        'total_executions': row[0],
                        'successful_executions': row[1],
                        'failed_executions': row[2],
                        'avg_execution_time_ms': row[3],
                        'avg_records_processed': row[4],
                        'avg_response_size_bytes': row[5],
                        'unique_datasets': row[6],
                        'last_execution': row[7],
                        'first_execution': row[8]
                    }
        except Exception as e:
            print(f"Error fetching logs summary stats: {e}")
            return {}

    def get_pipeline_logs(self, limit: int = 100, dataset_filter: str = None) -> List[Dict[str, Any]]:
        """Get pipeline execution logs from the database."""
        query = """
        SELECT 
            dataset_code,
            execution_timestamp,
            filter_params,
            records_fetched,
            records_processed,
            success,
            error_message,
            execution_time_ms,
            raw_response_size_bytes
        FROM pipeline_execution_logs
        """
        
        conditions = []
        params = []
        
        if dataset_filter and dataset_filter != 'All':
            conditions.append("dataset_code = %s")
            params.append(dataset_filter)
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY execution_timestamp DESC LIMIT %s"
        params.append(limit)
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(query, tuple(params))
                    rows = cursor.fetchall()
                    logs = []
                    for row in rows:
                        logs.append({
                            "dataset_code": row[0],
                            "execution_timestamp": row[1],
                            "filter_params": row[2],
                            "records_fetched": row[3],
                            "records_processed": row[4],
                            "success": row[5],
                            "error_message": row[6],
                            "execution_time_ms": row[7],
                            "raw_response_size_bytes": row[8]
                        })
                    return logs
        except Exception as e:
            return []