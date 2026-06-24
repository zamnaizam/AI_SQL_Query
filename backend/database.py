import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from loguru import logger
import re

def get_connection_uri(db_config: dict) -> str:
    """
    Constructs a SQLAlchemy connection string from connection details.
    """
    db_type = db_config.get("db_type", "sqlite").lower()
    
    if db_type == "sqlite":
        path = db_config.get("db_sqlite_path", "sample.db")
        # Ensure path is formatted correctly for sqlite:// URI
        return f"sqlite:///{path}"
        
    elif db_type == "mysql":
        user = db_config.get("db_user", "")
        password = db_config.get("db_password", "")
        host = db_config.get("db_host", "localhost")
        port = db_config.get("db_port", "3306")
        db_name = db_config.get("db_name", "")
        return f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{db_name}"
        
    elif db_type == "postgresql":
        user = db_config.get("db_user", "")
        password = db_config.get("db_password", "")
        host = db_config.get("db_host", "localhost")
        port = db_config.get("db_port", "5432")
        db_name = db_config.get("db_name", "")
        return f"postgresql://{user}:{password}@{host}:{port}/{db_name}"
        
    elif db_type == "mssql":
        user = db_config.get("db_user", "")
        password = db_config.get("db_password", "")
        host = db_config.get("db_host", "")
        port = db_config.get("db_port", "1433")
        db_name = db_config.get("db_name", "")
        driver = db_config.get("db_driver", "ODBC Driver 17 for SQL Server")
        # URL encode drivers if containing spaces, or let SQLAlchemy handle it
        return f"mssql+pyodbc://{user}:{password}@{host}:{port}/{db_name}?driver={driver}"
        
    elif db_type == "snowflake":
        user = db_config.get("db_user", "")
        password = db_config.get("db_password", "")
        account = db_config.get("db_account", "")
        db_name = db_config.get("db_name", "")
        schema = db_config.get("db_schema", "public")
        warehouse = db_config.get("db_warehouse", "")
        role = db_config.get("db_role", "")
        
        uri = f"snowflake://{user}:{password}@{account}/{db_name}/{schema}"
        params = []
        if warehouse:
            params.append(f"warehouse={warehouse}")
        if role:
            params.append(f"role={role}")
        if params:
            uri += "?" + "&".join(params)
        return uri
        
    else:
        raise ValueError(f"Unsupported database type: {db_type}")

class DatabaseManager:
    def __init__(self, db_config: dict):
        self.db_config = db_config
        self.connection_uri = get_connection_uri(db_config)
        self.engine = create_engine(self.connection_uri)
        
    def test_connection(self) -> tuple[bool, str]:
        """
        Attempts to connect to the database and runs a simple query.
        Returns (success, message).
        """
        try:
            with self.engine.connect() as conn:
                # Test query
                db_type = self.db_config.get("db_type", "sqlite").lower()
                if db_type == "oracle":
                    query = "SELECT 1 FROM DUAL"
                else:
                    query = "SELECT 1"
                conn.execute(text(query))
            return True, "Successfully connected to the database."
        except Exception as e:
            logger.error(f"Database connection failed: {str(e)}")
            return False, f"Connection failed: {str(e)}"

    def get_schema_metadata(self) -> dict:
        """
        Inspects the database schema using SQLAlchemy inspector.
        Returns a dictionary representing tables and their structure.
        """
        schema_info = {}
        try:
            inspector = inspect(self.engine)
            tables = inspector.get_table_names()
            
            for table_name in tables:
                columns = inspector.get_columns(table_name)
                pk = inspector.get_pk_constraint(table_name)
                fks = inspector.get_foreign_keys(table_name)
                
                cols_meta = []
                for col in columns:
                    cols_meta.append({
                        "name": col["name"],
                        "type": str(col["type"]),
                        "nullable": col.get("nullable", True),
                        "is_primary": col["name"] in pk.get("constrained_columns", [])
                    })
                
                fk_meta = []
                for fk in fks:
                    for constrained_col, referred_col in zip(fk["constrained_columns"], fk["referred_columns"]):
                        fk_meta.append({
                            "constrained_column": constrained_col,
                            "referred_table": fk["referred_table"],
                            "referred_column": referred_col
                        })
                        
                schema_info[table_name] = {
                    "columns": cols_meta,
                    "foreign_keys": fk_meta
                }
            return schema_info
        except Exception as e:
            logger.error(f"Failed to fetch schema metadata: {str(e)}")
            return {"error": str(e)}

    def get_schema_text(self, schema_metadata: dict) -> str:
        """
        Converts the database metadata dict into a clean text representation
        for LLM prompts.
        """
        if "error" in schema_metadata:
            return f"Error retrieving schema: {schema_metadata['error']}"
            
        schema_lines = []
        for table_name, table_info in schema_metadata.items():
            schema_lines.append(f"Table: {table_name}")
            schema_lines.append("  Columns:")
            for col in table_info["columns"]:
                pk_indicator = " (Primary Key)" if col["is_primary"] else ""
                nullable_indicator = "" if col["nullable"] else " NOT NULL"
                schema_lines.append(f"    - {col['name']} ({col['type']}){pk_indicator}{nullable_indicator}")
                
            if table_info["foreign_keys"]:
                schema_lines.append("  Foreign Keys:")
                for fk in table_info["foreign_keys"]:
                    schema_lines.append(
                        f"    - {fk['constrained_column']} REFERENCES {fk['referred_table']}({fk['referred_column']})"
                    )
            schema_lines.append("")
            
        return "\n".join(schema_lines)

    def execute_query(self, sql_query: str, limit: int = 100) -> dict:
        """
        Executes the given SELECT SQL query safely.
        Validates that it's a read-only SELECT query, formats the output, and handles errors.
        """
        # Clean query
        sql_query = sql_query.strip().rstrip(";")
        
        # Simple security validation to reject modifications
        forbidden_keywords = [
            r"\binsert\b", r"\bupdate\b", r"\bdelete\b", r"\bdrop\b", 
            r"\balter\b", r"\btruncate\b", r"\bcreate\b", r"\breplace\b"
        ]
        
        # Checking query tokens (case-insensitive)
        for keyword in forbidden_keywords:
            if re.search(keyword, sql_query, re.IGNORECASE):
                return {
                    "success": False,
                    "error": "Security validation failed: Only SELECT statements are allowed."
                }
                
        # Validate query starts with SELECT or WITH
        is_select = sql_query.strip().upper().startswith(("SELECT", "WITH", "SHOW", "EXPLAIN", "PRAGMA"))
        if not is_select:
            return {
                "success": False,
                "error": "Invalid SQL: Statement must be a SELECT, SHOW, or EXPLAIN query."
            }
            
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(sql_query))
                
                # Fetch columns
                columns = list(result.keys())
                
                # Fetch rows (up to limit)
                rows = []
                count = 0
                for row in result:
                    if count >= limit:
                        break
                    # Convert row to dictionary/values that are JSON serializable
                    row_data = {}
                    for col, val in zip(columns, row):
                        # Convert bytes/datetime to string for JSON serialization
                        if isinstance(val, (bytes, bytearray)):
                            row_data[col] = val.decode('utf-8', errors='replace')
                        elif hasattr(val, "isoformat"):
                            row_data[col] = val.isoformat()
                        else:
                            row_data[col] = val
                    rows.append(row_data)
                    count += 1
                    
                return {
                    "success": True,
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                    "total_returned": count
                }
                
        except Exception as e:
            logger.error(f"SQL Execution failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
