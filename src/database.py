from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict, Optional

import pandas as pd

from src.config import PROCESSED_DATA_DIR


class FinancialDatabase:
    """Small SQL layer.

    The project prefers DuckDB for analytics-style SQL if it is installed.
    If DuckDB is unavailable, the class falls back to SQLite so the project still runs.
    """

    def __init__(self, db_path: Optional[Path] = None) -> None:
        PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path or (PROCESSED_DATA_DIR / "financial_controls.db")
        self.engine = "sqlite"
        self.connection = None

        try:
            import duckdb  # type: ignore

            self.engine = "duckdb"
            self.db_path = self.db_path.with_suffix(".duckdb")
            self.connection = duckdb.connect(str(self.db_path))
        except Exception:
            self.engine = "sqlite"
            self.connection = sqlite3.connect(str(self.db_path))

    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()

    def load_dataframe(self, table_name: str, df: pd.DataFrame) -> None:
        if self.engine == "duckdb":
            self.connection.register("tmp_df", df)
            self.connection.execute(f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM tmp_df")
            self.connection.unregister("tmp_df")
        else:
            df.to_sql(table_name, self.connection, if_exists="replace", index=False)

    def load_datasets(self, datasets: Dict[str, pd.DataFrame]) -> None:
        for table_name, df in datasets.items():
            self.load_dataframe(table_name, df)

    def read_table(self, table_name: str) -> pd.DataFrame:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", self.connection)

    def query(self, sql: str) -> pd.DataFrame:
        return pd.read_sql_query(sql, self.connection)

    def execute(self, sql: str) -> None:
        cursor = self.connection.cursor()
        cursor.execute(sql)
        self.connection.commit()

    def execute_script(self, sql: str) -> None:
        if self.engine == "duckdb":
            self.connection.execute(sql)
        else:
            self.connection.executescript(sql)
            self.connection.commit()
