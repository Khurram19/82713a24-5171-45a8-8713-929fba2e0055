"""
Energy Data Dashboard - Complete Streamlit Application
Interactive dashboard for exploring energy statistics with normalized PostgreSQL schema
Includes: Analytics, Data Exploration, Logs, and System Information
"""

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from src.analytics.analyzer import EnergyAnalytics
import streamlit as st
from typing import Dict, List, Tuple, Optional
import psycopg2
from contextlib import contextmanager
from src.database.handler import EurostatDatabase
from src.config.settings import Config
from datetime import datetime, timedelta

# Set page configuration
st.set_page_config(
    page_title="Energy Data Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

def create_logs_tab(analytics: EnergyAnalytics):
    """Create the logs tab for viewing pipeline execution logs."""
    
    st.header("Pipeline Execution Logs")
    st.markdown("*Monitor pipeline performance and execution history*")
    
    # Get log summary statistics
    stats = analytics.get_logs_summary_stats()
    
    if stats:
        # Display summary metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Executions", f"{stats.get('total_executions', 0):,}")
        
        with col2:
            success_rate = stats.get('success_rate', 0)
            st.metric("Success Rate", f"{success_rate:.1f}%")
        
        with col3:
            avg_time = stats.get('avg_execution_time_ms', 0)
            st.metric("Avg Execution Time", f"{avg_time/1000:.1f}s" if avg_time else "N/A")
        
        with col4:
            avg_records = stats.get('avg_records_processed', 0)
            st.metric("Avg Records/Run", f"{avg_records:,.0f}" if avg_records else "N/A")
        
        # Additional stats
        col5, col6, col7, col8 = st.columns(4)
        
        with col5:
            st.metric("Successful Runs", f"{stats.get('successful_executions', 0):,}")
        
        with col6:
            st.metric("Failed Runs", f"{stats.get('failed_executions', 0):,}")
        
        with col7:
            unique_datasets = stats.get('unique_datasets', 0)
            st.metric("Datasets Processed", f"{unique_datasets}")
        
        with col8:
            avg_size = stats.get('avg_response_size_bytes', 0)
            avg_size_mb = avg_size / (1024 * 1024) if avg_size else 0
            st.metric("Avg Response Size", f"{avg_size_mb:.2f} MB")
        
        # Show execution timeline
        if stats.get('last_execution') and stats.get('first_execution'):
            st.info(f"**Timeline:** First execution: {stats['first_execution']} | Last execution: {stats['last_execution']}")
    
    # Filters for logs
    st.subheader("Execution Logs")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Get available datasets for filter
        ref_data = analytics.get_reference_data()
        dataset_options = ['All']
        if 'datasets' in ref_data and not ref_data['datasets'].empty:
            dataset_options.extend(ref_data['datasets']['dataset_code'].tolist())
        
        dataset_filter = st.selectbox("Filter by Dataset", dataset_options, index=0)
    
    with col2:
        log_limit = st.slider("Number of logs to display", 10, 500, 100, 10)
    
    # Fetch and display logs
    logs_df = analytics.get_pipeline_logs(limit=log_limit, dataset_filter=dataset_filter)
    
    if not logs_df.empty:
        # Display logs in an interactive table
        st.subheader(f"Recent {len(logs_df)} Executions")
        
        # Create a more readable display
        display_df = logs_df.copy()
        
        # Select and rename columns for display
        display_columns = {
            'log_id': 'ID',
            'dataset_code': 'Dataset',
            'execution_timestamp': 'Timestamp',
            'status': 'Status',
            'records_fetched': 'Fetched',
            'records_processed': 'Processed',
            'execution_time_sec': 'Time (s)',
            'response_size_mb': 'Size (MB)',
            'error_message': 'Error'
        }
        
        # Select only existing columns
        available_columns = {k: v for k, v in display_columns.items() if k in display_df.columns}
        display_df = display_df[list(available_columns.keys())]
        display_df.columns = list(available_columns.values())
        
        # Format numeric columns
        if 'Time (s)' in display_df.columns:
            display_df['Time (s)'] = display_df['Time (s)'].round(2)
        if 'Size (MB)' in display_df.columns:
            display_df['Size (MB)'] = display_df['Size (MB)'].round(3)
        
        # Display the table
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )
        
        # Show detailed view for failed executions
        failed_logs = logs_df[logs_df['success'] == False]
        if not failed_logs.empty:
            st.subheader("Failed Executions Details")
            
            for idx, row in failed_logs.iterrows():
                with st.expander(f"Failed execution {row['log_id']} - {row['dataset_code']} at {row['execution_timestamp']}"):
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.write(f"**Dataset:** {row['dataset_code']}")
                        st.write(f"**Timestamp:** {row['execution_timestamp']}")
                        st.write(f"**Records Fetched:** {row.get('records_fetched', 'N/A')}")
                        st.write(f"**Records Processed:** {row.get('records_processed', 'N/A')}")
                    
                    with col2:
                        st.write(f"**Execution Time:** {row.get('execution_time_sec', 'N/A')} seconds")
                        st.write(f"**Response Size:** {row.get('response_size_mb', 'N/A')} MB")
                    
                    if row.get('error_message'):
                        st.error(f"**Error:** {row['error_message']}")
                    
                    if row.get('filter_params'):
                        st.json(row['filter_params'])
        

        # Export logs
        if st.button("Export Logs to CSV"):
            csv = logs_df.to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name=f"pipeline_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
    
    else:
        st.info("No pipeline execution logs found in the database.")
        st.markdown("""
        **Possible reasons:**
        - No pipeline runs have been executed yet
        - Logs table is empty  
        - Database connection issues
        
        **To generate logs:** Run the energy pipeline manually or wait for the scheduled execution.
        """)


def create_analytics_tab(analytics: EnergyAnalytics):
    """Create the advanced analytics tab (existing functionality)."""
    data = None  # Will be fetched within the function
    
    st.header("Advanced Analytics")
    st.markdown("*Advanced analytical functions using database schema*")
    
    # If no data provided, fetch from database
    if data is None:
        st.info("Fetching data from database...")
        
        # Create filters for data fetching
        with st.sidebar:
            st.subheader("Data Filters")
            
            # Get reference data for filters
            ref_data = analytics.get_reference_data()
            
            dataset_code = None
            geo_codes = []
            nrg_bal_codes = []
            year_range = [None, None]
            
            if 'datasets' in ref_data and not ref_data['datasets'].empty:
                dataset_options = ref_data['datasets']['dataset_code'].tolist()
                dataset_code=st.multiselect("Dataset Codes", dataset_options, default=dataset_options)
            
            if 'countries' in ref_data and not ref_data['countries'].empty:
                country_options = ref_data['countries']['geo_code'].tolist()
                geo_codes = st.multiselect("Countries", country_options)

            if 'energy_balance_codes' in ref_data and not ref_data['energy_balance_codes'].empty:
                balance_options = ref_data['energy_balance_codes']['nrg_bal_code'].tolist()
                if dataset_code and 'nrg_cb_e' in dataset_code and len(dataset_code) == 1:
                    # If a specific dataset is selected, filter balance codes accordingly
                    balance_options=["GEP"]
                nrg_bal_codes = st.multiselect("Energy Balance Codes", balance_options)
            
            # Year range
            col1, col2 = st.columns(2)
            with col1:
                year_from = st.number_input("From Year", min_value=1990, max_value=2030, value=2010)
            with col2:
                year_to = st.number_input("To Year", min_value=1990, max_value=2030, value=2023)
            
            year_range = [year_from, year_to]
        
        # Fetch filtered data
        filters = {
            'dataset_code': dataset_code,
            'geo_codes': geo_codes,
            'nrg_bal_codes': nrg_bal_codes,
            'year_range': year_range
        }
        
        data = analytics.get_energy_data_with_labels(filters)
        
        if data.empty:
            st.warning("No data found with the selected filters. Please adjust your selection.")
            return
        
        st.success(f"Loaded {len(data):,} records from database")
    
    # Trend Analysis
    st.subheader("Trend Analysis")
    
    trend_results = analytics.create_trend_analysis(data, group_by='geo_code')
    if trend_results:
        # Create summary metrics
        strong_trends = sum(1 for t in trend_results.values() if t['trend_strength'] == 'Strong')
        increasing_trends = sum(1 for t in trend_results.values() if t['trend_direction'] == 'Increasing')
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Countries Analyzed", len(trend_results))
        
        with col2:
            st.metric("Strong Trends", strong_trends)
        
        with col3:
            st.metric("Increasing Trends", increasing_trends)
        
        with col4:
            st.metric("Decreasing Trends", len(trend_results) - increasing_trends)
        
        # Show detailed trend analysis
        if st.checkbox("Show Detailed Trend Analysis"):
            trend_df = pd.DataFrame(trend_results).T.reset_index()
            trend_df.columns = ['Country'] + list(trend_df.columns[1:])
            st.dataframe(trend_df, use_container_width=True)
    
    # Growth Rates
    st.subheader("Growth Rate Analysis")
    
    growth_data = analytics.calculate_growth_rates(data)
    
    if not growth_data.empty and 'growth_rate' in growth_data.columns:
        # Filter out infinite values
        growth_clean = growth_data[np.isfinite(growth_data['growth_rate'])].copy()
        
        if not growth_clean.empty:
            # Group by country for better visualization
            if len(growth_clean['geo_code'].unique()) > 10:
                growth_clean = growth_clean[growth_clean['geo_code'].isin(geo_codes)]
                
            
            fig_growth = px.line(
                growth_clean,
                x='time_period',
                y='growth_rate',
                line_dash='geo_code',
                color='nrg_bal_code',
                title='Year-over-Year Growth Rates by Country',
                labels={'growth_rate': 'Growth Rate (%)', 'time_period': 'Year'},
                hover_data=['geo_label', 'nrg_bal_code'],
                width=1500,
            )
            fig_growth.update_layout(template='plotly_white')
            st.plotly_chart(fig_growth, use_container_width=True)
            
            # Summary statistics
            growth_summary = growth_clean.groupby('geo_code')['growth_rate'].agg([
                'mean', 'std', 'min', 'max'
            ]).reset_index()
            growth_summary.columns = ['Country', 'Avg Growth (%)', 'Volatility', 'Min Growth (%)', 'Max Growth (%)']
            st.dataframe(growth_summary.round(2), use_container_width=True)
    
    # Forecasting
    st.subheader("Simple Forecasting")
    
    if not data.empty:
        countries = sorted(data['geo_code'].unique())
        balance_codes = sorted(data['nrg_bal_code'].unique()) if 'nrg_bal_code' in data.columns else []
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            selected_country = st.selectbox("Select country for forecast:", countries)
        
        with col2:
            selected_balance = st.selectbox(
                "Select energy balance (optional):", 
                ['All'] + balance_codes,
                index=0
            )
        
        with col3:
            forecast_periods = st.slider("Forecast periods (years):", 1, 10, 5)
        
        if selected_country:
            balance_filter = None if selected_balance == 'All' else selected_balance
            
            forecast_fig = analytics.create_forecasting_chart(
                data, selected_country, balance_filter, forecast_periods
            )
            
            if forecast_fig.data:
                st.plotly_chart(forecast_fig, use_container_width=True)
                st.info("This is a simple linear extrapolation with confidence bands. Real forecasting requires more sophisticated models.")
            else:
                st.warning("No data available for forecasting with selected parameters.")
    
    # Anomaly Detection
    st.subheader("Anomaly Detection")
    
    col1, col2 = st.columns(2)
    
    with col1:
        anomaly_threshold = st.slider("Z-score threshold:", 1.0, 4.0, 2.0, 0.1)
    
    with col2:
        anomaly_group = st.selectbox("Group by:", ['geo_code', 'nrg_bal_code'], index=0)
    
    anomaly_data = analytics.detect_anomalies(data, anomaly_threshold, anomaly_group)
    anomalies = anomaly_data[anomaly_data['is_anomaly']] if 'is_anomaly' in anomaly_data.columns else pd.DataFrame()
    
    if not anomalies.empty:
        st.write(f"Found {len(anomalies):,} anomalies:")
        
        # Show anomalies on scatter plot
        fig_anomaly = px.scatter(
            anomaly_data,
            x='time_period',
            y='value',
            color='is_anomaly',
            hover_data=['geo_code', 'geo_label', 'z_score', 'nrg_bal_code'],
            title='Anomaly Detection Results',
            color_discrete_map={True: 'red', False: 'blue'},
            labels={'time_period': 'Year', 'value': 'Energy Value'}
        )
        fig_anomaly.update_layout(template='plotly_white')
        st.plotly_chart(fig_anomaly, use_container_width=True)
        
        # Show anomaly details
        anomaly_summary = anomalies[['geo_code', 'geo_label', 'time_period', 'value', 'z_score', 'nrg_bal_code']].sort_values('z_score', ascending=False)
        st.dataframe(anomaly_summary.round(3), use_container_width=True)
    else:
        st.info("No anomalies detected with the current threshold.")
    
    # Data Summary
    st.subheader("Data Summary")
    
    if not data.empty:
        summary_cols = st.columns(4)
        
        with summary_cols[0]:
            st.metric("Total Records", f"{len(data):,}")
        
        with summary_cols[1]:
            st.metric("Countries", data['geo_code'].nunique())
        
        with summary_cols[2]:
            st.metric("Years", f"{data['time_period'].min()} - {data['time_period'].max()}")
        
        with summary_cols[3]:
            if 'nrg_bal_code' in data.columns:
                st.metric("Balance Types", data['nrg_bal_code'].nunique())
    
    # Raw data preview
    if st.checkbox("Show Raw Data Preview"):
        st.dataframe(data.head(100), use_container_width=True)


def create_data_overview_tab(analytics: EnergyAnalytics):
    """Create data overview tab with basic statistics."""
    
    st.header("Data Overview")
    st.markdown("*Database statistics and data overview*")
    
    # Get reference data summary
    ref_data = analytics.get_reference_data()
    
    if ref_data:
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            if 'countries' in ref_data:
                st.metric("Countries", len(ref_data['countries']))
        
        with col2:
            if 'datasets' in ref_data:
                st.metric("Datasets", len(ref_data['datasets']))
        
        with col3:
            if 'energy_balances' in ref_data:
                st.metric("Energy Balances", len(ref_data['energy_balances']))
        
        with col4:
            if 'energy_products' in ref_data:
                st.metric("Energy Products", len(ref_data['energy_products']))
        
        # Show datasets info
        if 'datasets' in ref_data and not ref_data['datasets'].empty:
            st.subheader("Available Datasets")
            st.dataframe(ref_data['datasets'], use_container_width=True, hide_index=True)
        
        # Show countries
        if 'countries' in ref_data and not ref_data['countries'].empty:
            st.subheader("Countries")
            # Display in columns for better layout
            countries_df = ref_data['countries']
            num_cols = 3
            cols = st.columns(num_cols)
            for idx, row in countries_df.iterrows():
                col_idx = idx % num_cols
                cols[col_idx].write(f"**{row['geo_code']}:** {row['geo_name']}")


def main_dashboard():
    """Main dashboard with tabs."""
    
    st.title("Energy Data Dashboard")
    st.markdown("*Interactive dashboard for Eurostat energy statistics*")
    
    # Initialize analytics
    try:
        analytics = EnergyAnalytics()
        st.sidebar.success("Database connected")
        
        # Add pipeline trigger button in sidebar
        st.sidebar.markdown("---")
        st.sidebar.subheader("Pipeline Control")
        
        if st.sidebar.button("Run Energy Pipeline", type="primary", help="Manually execute the energy pipeline to fetch latest data"):
            with st.spinner("Executing energy pipeline... This may take several minutes."):
                try:
                    # Import and run the energy pipeline
                    import subprocess
                    import sys
                    import os
                    
                    # Get the directory of the current script
                    script_dir = os.path.dirname(os.path.abspath(__file__))
                    pipeline_script = os.path.join(script_dir, "energy_pipeline.py")
                    
                    # Check if pipeline script exists
                    if os.path.exists(pipeline_script):
                        # Run the pipeline script
                        result = subprocess.run([sys.executable, pipeline_script], 
                                              capture_output=True, text=True, cwd=script_dir)
                        
                        if result.returncode == 0:
                            st.sidebar.success("Pipeline executed successfully!")
                            st.success("Data has been refreshed. You can now view the updated data in the analytics tabs.")
                            
                            # Show some output if available
                            if result.stdout:
                                with st.expander("Pipeline Execution Output"):
                                    st.text(result.stdout)
                        else:
                            st.sidebar.error("Pipeline execution failed!")
                            st.error(f"Error: {result.stderr}")
                            
                            if result.stdout:
                                with st.expander("Pipeline Output"):
                                    st.text(result.stdout)
                    else:
                        st.sidebar.error("Pipeline script not found!")
                        st.error(f"Pipeline script not found at: {pipeline_script}")
                        st.info("Please ensure energy_pipeline.py exists in the same directory.")
                        
                except Exception as e:
                    st.sidebar.error("Pipeline execution failed!")
                    st.error(f"Error executing pipeline: {str(e)}")
                    st.error("Please check the logs for more details.")
        
        # Show pipeline status in sidebar
        try:
            logs_stats = analytics.get_logs_summary_stats()
            if logs_stats and logs_stats.get('last_execution'):
                st.sidebar.info(f"Last run: {logs_stats['last_execution']}")
            else:
                st.sidebar.info("No execution history found")
        except Exception as e:
            st.sidebar.warning("Could not fetch status")
            
    except Exception as e:
        st.error(f"Failed to initialize analytics: {e}")
        st.error("Please check your database configuration and connection.")
        return
    
    # Create tabs
    tab1, tab2, tab3, tab4 = st.tabs(["Data Overview", "Advanced Analytics", "Pipeline Logs", "System Info"])
    
    with tab1:
        create_data_overview_tab(analytics)
    
    with tab2:
        create_analytics_tab(analytics)
    
    with tab3:
        create_logs_tab(analytics)
    
    with tab4:
        create_system_info_tab(analytics)


def create_system_info_tab(analytics: EnergyAnalytics):
    """Create system information tab."""
    
    st.header("System Information")
    st.markdown("*Database schema and system details*")
    
    # Database connection info
    st.subheader("Database Connection")
    db_config = analytics.db_config
    
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Host:** {db_config.get('host', 'N/A')}")
        st.write(f"**Database:** {db_config.get('database', 'N/A')}")
        st.write(f"**User:** {db_config.get('user', 'N/A')}")
    
    with col2:
        st.write(f"**Port:** {db_config.get('port', 'N/A')}")
        
        # Test connection
        try:
            with analytics.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT version();")
                    version = cursor.fetchone()[0]
                    st.success(f"**Status:** Connected")
                    st.write(f"**Version:** {version}")
        except Exception as e:
            st.error(f"**Status:** Connection Failed")
            st.error(f"**Error:** {e}")
    
    # Schema information
    st.subheader("Database Schema")
    
    schema_info = """
    **Normalized Schema Structure:**
    
    **Reference Tables:**
    - `geo_entities` - Geographic entities (countries, regions)
    - `energy_balance_codes` - Energy balance types
    - `energy_product_codes` - Energy products (SIEC codes)
    - `unit_codes` - Units of measurement
    - `frequency_codes` - Data frequency codes
    - `datasets` - Available datasets
    
    **Fact Table:**
    - `energy_statistics` - Main data table with foreign keys to reference tables
    
    **Operational Tables:**
    - `pipeline_execution_logs` - Pipeline execution logs
    
    **Views:**
    - `energy_data_with_labels` - Denormalized view with all labels
    """
    
    st.markdown(schema_info)
    
    # Table counts
    try:
        with analytics.get_connection() as conn:
            table_queries = {
                'energy_statistics': "SELECT COUNT(*) FROM energy_statistics",
                'geo_entities': "SELECT COUNT(*) FROM geo_entities",
                'energy_balance_codes': "SELECT COUNT(*) FROM energy_balance_codes",
                'energy_product_codes': "SELECT COUNT(*) FROM energy_product_codes",
                'unit_codes': "SELECT COUNT(*) FROM unit_codes",
                'datasets': "SELECT COUNT(*) FROM datasets",
                'pipeline_execution_logs': "SELECT COUNT(*) FROM pipeline_execution_logs"
            }
            
            st.subheader("Table Statistics")
            col1, col2 = st.columns(2)
            
            for i, (table, query) in enumerate(table_queries.items()):
                try:
                    cursor = conn.cursor()
                    cursor.execute(query)
                    count = cursor.fetchone()[0]
                    
                    if i % 2 == 0:
                        col1.metric(f"{table.replace('_', ' ').title()}", f"{count:,}")
                    else:
                        col2.metric(f"{table.replace('_', ' ').title()}", f"{count:,}")
                except Exception as e:
                    if i % 2 == 0:
                        col1.error(f"{table}: Error")
                    else:
                        col2.error(f"{table}: Error")
    
    except Exception as e:
        st.error(f"Could not fetch table statistics: {e}")


# Streamlit app integration function
def run_analytics_app():
    """Run the analytics application as standalone Streamlit app."""
    main_dashboard()


if __name__ == "__main__":
    run_analytics_app()
