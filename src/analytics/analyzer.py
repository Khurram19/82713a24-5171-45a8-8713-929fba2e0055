"""
Energy Data Analytics
Analytics functions for energy data using normalized database schema
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from typing import Any, Dict, List, Tuple, Optional
import psycopg2
from contextlib import contextmanager

from ..config.settings import Config
from ..database.handler import EurostatDatabase


class EnergyAnalytics:
    """Advanced analytics functions for energy data using normalized database schema."""
    
    def __init__(self, db_config: Dict[str, str] = None):
        """Initialize analytics with database connection."""
        self.db_config = db_config or Config.get_database_config()
        self.database = EurostatDatabase(self.db_config)
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = psycopg2.connect(**self.db_config)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def get_energy_data_with_labels(self, filters: Dict = None) -> pd.DataFrame:
        """Get energy data with all labels using the normalized view."""
        base_query = """
        SELECT 
            id, dataset_code, dataset_name, geo_code, geo_label, 
            time_period, unit_code, unit_label, nrg_bal_code, nrg_bal_label,
            siec_code, siec_label, freq_code, freq_label, value,
            created_at, updated_at
        FROM energy_data_with_labels
        WHERE value IS NOT NULL
        """
        
        conditions = []
        params = []
        
        if filters:
            if 'dataset_code' in filters and filters['dataset_code']:
                if isinstance(filters['dataset_code'], list):
                    placeholders = ','.join(['%s'] * len(filters['dataset_code']))
                    conditions.append(f"dataset_code IN ({placeholders})")
                    params.extend(filters['dataset_code'])
                else:
                    conditions.append("dataset_code = %s")
                    params.append(filters['dataset_code'])
            
            if 'geo_codes' in filters and filters['geo_codes']:
                placeholders = ','.join(['%s'] * len(filters['geo_codes']))
                conditions.append(f"geo_code IN ({placeholders})")
                params.extend(filters['geo_codes'])
            
            if 'year_range' in filters:
                if filters['year_range'][0]:
                    conditions.append("CAST(time_period AS INTEGER) >= %s")
                    params.append(filters['year_range'][0])
                if filters['year_range'][1]:
                    conditions.append("CAST(time_period AS INTEGER) <= %s")
                    params.append(filters['year_range'][1])
            
            if 'nrg_bal_codes' in filters and filters['nrg_bal_codes']:
                placeholders = ','.join(['%s'] * len(filters['nrg_bal_codes']))
                conditions.append(f"nrg_bal_code IN ({placeholders})")
                params.extend(filters['nrg_bal_codes'])
        
        if conditions:
            base_query += " AND " + " AND ".join(conditions)
        
        base_query += " ORDER BY geo_code, time_period, nrg_bal_code"
        
        try:
            with self.get_connection() as conn:
                return pd.read_sql(base_query, conn, params=params)
        except Exception as e:
            print(f"Error fetching data: {e}")
            return pd.DataFrame()
    
    def calculate_growth_rates(self, data: pd.DataFrame, value_col: str = 'value', 
                              group_cols: List[str] = ['geo_code', 'nrg_bal_code'], 
                              time_col: str = 'time_period') -> pd.DataFrame:
        """Calculate year-over-year growth rates."""
        if data.empty:
            return pd.DataFrame()
        
        # Ensure time_period is numeric
        data = data.copy()
        data[time_col] = pd.to_numeric(data[time_col], errors='coerce')
        
        # Sort data
        data = data.sort_values(group_cols + [time_col])
        
        # Calculate growth rates
        data['growth_rate'] = data.groupby(group_cols)[value_col].pct_change() * 100
        
        return data
    
    def get_country_summary(self, dataset_codes: List[str] = None) -> pd.DataFrame:
        """Get country summary from the normalized view."""
        query = """
        SELECT * FROM energy_summary_by_country
        """
        
        if dataset_codes:
            placeholders = ','.join(['%s'] * len(dataset_codes))
            query += f" WHERE dataset_code IN ({placeholders})"
            params = dataset_codes
        else:
            params = []
        
        query += " ORDER BY geo_code, time_period"
        
        try:
            with self.get_connection() as conn:
                return pd.read_sql(query, conn, params=params)
        except Exception as e:
            print(f"Error fetching country summary: {e}")
            return pd.DataFrame()
    
    def get_reference_data(self) -> Dict[str, pd.DataFrame]:
        """Get all reference data from normalized tables."""
        reference_tables = {
            'countries': 'SELECT geo_code, geo_name FROM geo_entities ORDER BY geo_name',
            'energy_balance_codes': 'SELECT nrg_bal_code, nrg_bal_name FROM energy_balance_codes ORDER BY nrg_bal_name',
            'energy_product_codes': 'SELECT siec_code, siec_name FROM energy_product_codes ORDER BY siec_name',
            'unit_codes': 'SELECT unit_code, unit_name FROM unit_codes ORDER BY unit_name',
            'datasets': 'SELECT dataset_code, dataset_name, description FROM datasets ORDER BY dataset_name'
        }
        
        result = {}
        try:
            with self.get_connection() as conn:
                for table_name, query in reference_tables.items():
                    result[table_name] = pd.read_sql(query, conn)
        except Exception as e:
            print(f"Error fetching reference data: {e}")
        
        return result
    
    def get_data_availability(self) -> pd.DataFrame:
        """Get data availability overview."""
        query = """
        SELECT 
            dataset_code,
            COUNT(*) as total_records,
            COUNT(DISTINCT geo_code) as countries,
            COUNT(DISTINCT time_period) as time_periods,
            MIN(time_period) as earliest_year,
            MAX(time_period) as latest_year,
            COUNT(DISTINCT nrg_bal_code) as balance_codes,
            COUNT(DISTINCT siec_code) as product_codes
        FROM energy_statistics
        GROUP BY dataset_code
        ORDER BY dataset_code
        """
        
        try:
            with self.get_connection() as conn:
                return pd.read_sql(query, conn)
        except Exception as e:
            print(f"Error fetching data availability: {e}")
            return pd.DataFrame()
    
    def aggregate_by_country_and_year(self, dataset_code: str, 
                                     balance_codes: List[str] = None) -> pd.DataFrame:
        """Aggregate energy data by country and year."""
        query = """
        SELECT 
            es.geo_code,
            ge.geo_name,
            es.time_period,
            SUM(es.value) as total_value,
            COUNT(*) as record_count,
            uc.unit_name
        FROM energy_statistics es
        LEFT JOIN geo_entities ge ON es.geo_code = ge.geo_code
        LEFT JOIN unit_codes uc ON es.unit_code = uc.unit_code
        WHERE es.dataset_code = %s
        """
        
        params = [dataset_code]
        
        if balance_codes:
            placeholders = ','.join(['%s'] * len(balance_codes))
            query += f" AND es.nrg_bal_code IN ({placeholders})"
            params.extend(balance_codes)
        
        query += """
        GROUP BY es.geo_code, ge.geo_name, es.time_period, uc.unit_name
        ORDER BY es.geo_code, es.time_period
        """
        
        try:
            with self.get_connection() as conn:
                return pd.read_sql(query, conn, params=params)
        except Exception as e:
            print(f"Error fetching aggregated data: {e}")
            return pd.DataFrame()
    
    def get_top_countries(self, dataset_code: str, n: int = 10, 
                         metric: str = 'total_value') -> pd.DataFrame:
        """Get top N countries by total energy value."""
        query = """
        SELECT 
            es.geo_code,
            ge.geo_name,
            SUM(es.value) as total_value,
            AVG(es.value) as avg_value,
            COUNT(*) as record_count,
            MIN(es.time_period) as first_year,
            MAX(es.time_period) as last_year
        FROM energy_statistics es
        LEFT JOIN geo_entities ge ON es.geo_code = ge.geo_code
        WHERE es.dataset_code = %s AND es.value IS NOT NULL
        GROUP BY es.geo_code, ge.geo_name
        ORDER BY {} DESC
        LIMIT %s
        """.format(metric)
        
        try:
            with self.get_connection() as conn:
                return pd.read_sql(query, conn, params=[dataset_code, n])
        except Exception as e:
            print(f"Error fetching top countries: {e}")
            return pd.DataFrame()

    def create_trend_analysis(self, data: pd.DataFrame, group_by: str = 'geo_code') -> Dict:
        """Perform trend analysis on energy data with improved statistics."""
        if data.empty:
            return {}
        
        # Convert time_period to numeric
        data = data.copy()
        data['year'] = pd.to_numeric(data['time_period'], errors='coerce')
        data = data.dropna(subset=['year', 'value'])
        
        # Calculate trends by group
        trends = {}
        
        for group_value in data[group_by].unique():
            if pd.isna(group_value):
                continue
                
            group_data = data[data[group_by] == group_value]
            yearly_totals = group_data.groupby('year')['value'].sum().reset_index()
            
            if len(yearly_totals) > 2:
                x = yearly_totals['year'].values
                y = yearly_totals['value'].values
                
                # Linear regression
                n = len(x)
                x_mean = np.mean(x)
                y_mean = np.mean(y)
                
                if np.sum((x - x_mean) ** 2) > 0:  # Avoid division by zero
                    slope = np.sum((x - x_mean) * (y - y_mean)) / np.sum((x - x_mean) ** 2)
                    intercept = y_mean - slope * x_mean
                    
                    # R-squared
                    y_pred = slope * x + intercept
                    ss_res = np.sum((y - y_pred) ** 2)
                    ss_tot = np.sum((y - y_mean) ** 2)
                    r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
                    
                    trends[group_value] = {
                        'slope': slope,
                        'intercept': intercept,
                        'r_squared': r_squared,
                        'trend_direction': 'Increasing' if slope > 0 else 'Decreasing',
                        'trend_strength': 'Strong' if r_squared > 0.7 else 'Moderate' if r_squared > 0.3 else 'Weak',
                        'data_points': len(yearly_totals),
                        'year_range': f"{int(x.min())}-{int(x.max())}"
                    }
        
        return trends
    

    def create_forecasting_chart(self, data: pd.DataFrame, 
                               country: str, 
                               nrg_bal_code: str = None,
                               periods: int = 5) -> go.Figure:
        """Create forecasting visualization with improved filtering."""
        # Filter data for specific country
        country_data = data[data['geo_code'] == country].copy()
        
        if nrg_bal_code:
            country_data = country_data[country_data['nrg_bal_code'] == nrg_bal_code]
        
        if country_data.empty:
            fig = go.Figure()
            fig.add_annotation(
                text=f"No data available for {country}",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle'
            )
            return fig
        
        # Convert time_period to numeric and group by year
        country_data['year'] = pd.to_numeric(country_data['time_period'], errors='coerce')
        yearly_data = country_data.groupby('year')['value'].sum().reset_index()
        yearly_data = yearly_data.sort_values('year').dropna()
        
        if len(yearly_data) < 2:
            fig = go.Figure()
            fig.add_annotation(
                text=f"Insufficient data for forecasting ({len(yearly_data)} points)",
                xref="paper", yref="paper",
                x=0.5, y=0.5, xanchor='center', yanchor='middle'
            )
            return fig
        
        # Simple linear regression for forecast
        x = yearly_data['year'].values
        y = yearly_data['value'].values
        
        # Fit line
        try:
            slope, intercept = np.polyfit(x, y, 1)
        except Exception:
            # Fallback to simple mean if polyfit fails
            slope = 0
            intercept = np.mean(y)
        
        # Create forecast
        last_year = int(x.max())
        forecast_years = np.arange(last_year + 1, last_year + periods + 1)
        forecast_values = slope * forecast_years + intercept
        
        # Create plot
        fig = go.Figure()
        
        # Historical data
        fig.add_trace(go.Scatter(
            x=yearly_data['year'],
            y=yearly_data['value'],
            mode='lines+markers',
            name='Historical',
            line=dict(color='blue'),
            hovertemplate='Year: %{x}<br>Value: %{y:,.0f}<extra></extra>'
        ))
        
        # Trend line
        trend_x = np.concatenate([x, forecast_years])
        trend_y = slope * trend_x + intercept
        
        fig.add_trace(go.Scatter(
            x=trend_x,
            y=trend_y,
            mode='lines',
            name='Trend Line',
            line=dict(color='red', dash='dash'),
            opacity=0.7,
            hovertemplate='Year: %{x}<br>Trend: %{y:,.0f}<extra></extra>'
        ))
        
        # Forecast
        fig.add_trace(go.Scatter(
            x=forecast_years,
            y=forecast_values,
            mode='lines+markers',
            name='Forecast',
            line=dict(color='orange'),
            marker=dict(symbol='diamond'),
            hovertemplate='Year: %{x}<br>Forecast: %{y:,.0f}<extra></extra>'
        ))
        
        # Add confidence bands (simple approach)
        if len(y) > 2:
            residuals = y - (slope * x + intercept)
            std_error = np.std(residuals)
            
            # Upper and lower bounds for forecast
            upper_bound = forecast_values + 2 * std_error
            lower_bound = forecast_values - 2 * std_error
            
            fig.add_trace(go.Scatter(
                x=np.concatenate([forecast_years, forecast_years[::-1]]),
                y=np.concatenate([upper_bound, lower_bound[::-1]]),
                fill='toself',
                fillcolor='rgba(255, 165, 0, 0.2)',
                line=dict(color='rgba(255, 255, 255, 0)'),
                showlegend=False,
                name='Confidence Band',
                hoverinfo='skip'
            ))
        
        title_parts = [f'Energy Forecast for {country}']
        if nrg_bal_code:
            title_parts.append(f'({nrg_bal_code})')
        
        fig.update_layout(
            title=' '.join(title_parts),
            xaxis_title='Year',
            yaxis_title='Energy Value',
            hovermode='x unified',
            template='plotly_white'
        )
        
        return fig
    

    def detect_anomalies(self, data: pd.DataFrame, 
                        threshold: float = 2.0,
                        group_by: str = 'geo_code') -> pd.DataFrame:
        """Detect anomalies using Z-score method with improved handling."""
        if data.empty:
            return data
        
        data = data.copy()
        
        # Calculate z-scores by group
        def calculate_zscore(group):
            if len(group) < 3:  # Need minimum data points for meaningful z-score
                group['z_score'] = 0
                group['is_anomaly'] = False
                return group
                
            mean_val = group['value'].mean()
            std_val = group['value'].std()
            
            if std_val > 0 and not np.isnan(std_val):
                group['z_score'] = (group['value'] - mean_val) / std_val
            else:
                group['z_score'] = 0
            
            group['is_anomaly'] = np.abs(group['z_score']) > threshold
            return group
        
        data_with_zscore = data.groupby(group_by).apply(calculate_zscore)
        return data_with_zscore.reset_index(drop=True)


    def create_efficiency_metrics(self, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate energy efficiency metrics using balance codes."""
        if data.empty:
            return pd.DataFrame()
        
        # Get latest year data
        data['year'] = pd.to_numeric(data['time_period'], errors='coerce')
        latest_year = data['year'].max()
        
        if pd.isna(latest_year):
            return pd.DataFrame()
        
        latest_data = data[data['year'] == latest_year].copy()
        
        # Group by country and balance type
        country_balance = latest_data.groupby(['geo_code', 'geo_label', 'nrg_bal_code'])['value'].sum().reset_index()
        
        # Define production and consumption categories
        production_codes = ['GEP', 'PPRD', 'TO_EL']  # Gross electricity production, primary production, total electricity
        consumption_codes = ['FC_E', 'FC_IND_E', 'FC_TRA_E', 'FC_OTH_CP_E', 'FC_OTH_HH_E', 'TIC_E']  # Final consumption codes
        
        # Calculate production totals
        production_data = country_balance[
            country_balance['nrg_bal_code'].isin(production_codes)
        ].groupby(['geo_code', 'geo_label'])['value'].sum().reset_index()
        production_data.columns = ['geo_code', 'geo_label', 'production']
        
        # Calculate consumption totals
        consumption_data = country_balance[
            country_balance['nrg_bal_code'].isin(consumption_codes)
        ].groupby(['geo_code', 'geo_label'])['value'].sum().reset_index()
        consumption_data.columns = ['geo_code', 'geo_label', 'consumption']
        
        # Merge and calculate efficiency metrics
        efficiency_data = pd.merge(production_data, consumption_data, on=['geo_code', 'geo_label'], how='outer')
        efficiency_data = efficiency_data.fillna(0)
        
        # Calculate various efficiency ratios
        efficiency_data['production_consumption_ratio'] = np.where(
            efficiency_data['consumption'] != 0,
            efficiency_data['production'] / efficiency_data['consumption'],
            np.nan
        )
        
        efficiency_data['net_energy_balance'] = efficiency_data['production'] - efficiency_data['consumption']
        
        # Self-sufficiency rate
        efficiency_data['self_sufficiency_rate'] = np.where(
            efficiency_data['consumption'] != 0,
            (efficiency_data['production'] / efficiency_data['consumption']) * 100,
            np.nan
        )
        
        # Energy intensity (inverse efficiency)
        total_energy = efficiency_data['production'] + efficiency_data['consumption']
        efficiency_data['energy_intensity'] = np.where(
            total_energy != 0,
            efficiency_data['consumption'] / total_energy,
            np.nan
        )
        
        # Clean up infinite values
        numeric_cols = ['production_consumption_ratio', 'self_sufficiency_rate', 'energy_intensity']
        for col in numeric_cols:
            if col in efficiency_data.columns:
                efficiency_data[col] = efficiency_data[col].replace([np.inf, -np.inf], np.nan)
        
        # Filter out rows with no meaningful data
        efficiency_data = efficiency_data[
            (efficiency_data['production'] > 0) | (efficiency_data['consumption'] > 0)
        ]
        
        return efficiency_data.sort_values('production_consumption_ratio', ascending=False, na_position='last')
    
    def get_logs_summary_stats(self) -> Dict:
        
        
        try:
                result = self.database.get_logs_summary_stats()
                if result:
                    stats = result
                    # Calculate success rate
                    if stats['total_executions'] > 0:
                        stats['success_rate'] = (stats['successful_executions'] / stats['total_executions']) * 100
                    else:
                        stats['success_rate'] = 0
                    return stats
        except Exception as e:
            return {}
    def get_pipeline_logs(self, limit: int = 100, dataset_filter: str = None) -> List[Dict[str, Any]]:
        try:
            logs = self.database.get_pipeline_logs(limit=limit, dataset_filter=dataset_filter)
            df = pd.DataFrame(logs)
            if not df.empty:
                df['execution_time_sec'] = df['execution_time_ms'] / 1000.0
                df['response_size_mb'] = df['raw_response_size_bytes'] / (1024 * 1024)
                df['status'] = df['success'].map({True: 'Success', False: 'Failed'})
            return df
        except Exception as e:
            return pd.DataFrame()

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
                logs_df = pd.read_sql(query, conn, params=params)
                
                # Format the data for better display
                if not logs_df.empty:
                    logs_df['execution_time_sec'] = logs_df['execution_time_ms'] / 1000.0
                    logs_df['response_size_mb'] = logs_df['raw_response_size_bytes'] / (1024 * 1024)
                    logs_df['status'] = logs_df['success'].map({True: 'Success', False: 'Failed'})
                    
                return logs_df
        except Exception as e:
            st.error(f"Error fetching pipeline logs: {e}")
            return pd.DataFrame()