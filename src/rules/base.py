from abc import ABC, abstractmethod
import pandas as pd
import duckdb

class BaseRule(ABC):
    @property
    @abstractmethod
    def id(self) -> str:
        """Unique identifier for the rule (e.g. 'null_violations')"""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of the rule"""
        pass

    @property
    @abstractmethod
    def category(self) -> str:
        """Category of the rule: 'schema' or 'content'"""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Short description of what the rule validates and how it cleans it"""
        pass

    @abstractmethod
    def analyze(self, con: duckdb.DuckDBPyConnection, raw_table: str, ref_table: str) -> dict:
        """
        Analyzes the raw table in DuckDB to find violations.
        
        Returns:
            dict with fields:
                - is_violated (bool): True if violations exist
                - failed_count (int): Number of violating records
                - sample_rows (pd.DataFrame): DataFrame with columns [customer_id, raw_value, proposed_value, description]
        """
        pass

    @abstractmethod
    def get_sql_repair_expressions(self) -> dict:
        """
        Returns a dictionary mapping column names to their SQL repair expressions.
        e.g., {'signup_date': 'COALESCE(...)', 'is_active': 'CASE WHEN ...'}
        """
        pass
