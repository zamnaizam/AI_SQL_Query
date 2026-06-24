from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from loguru import logger

# Import modules
from backend.database import DatabaseManager
from backend.agent import SQLAgent
from backend.config import settings

app = FastAPI(
    title="AI SQL Query Generator Backend",
    description="Backend API for generating, executing, and optimizing SQL queries using Agentic AI.",
    version="1.0.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- PYDANTIC SCHEMAS ---

class DbConfig(BaseModel):
    db_type: str = Field(..., description="Database type (sqlite, mysql, postgresql, mssql, snowflake)")
    db_sqlite_path: Optional[str] = Field(None, description="Path to SQLite database file")
    db_user: Optional[str] = Field(None, description="Username")
    db_password: Optional[str] = Field(None, description="Password")
    db_host: Optional[str] = Field(None, description="Host address")
    db_port: Optional[str] = Field(None, description="Port number")
    db_name: Optional[str] = Field(None, description="Database name")
    db_warehouse: Optional[str] = Field(None, description="Snowflake Warehouse")
    db_role: Optional[str] = Field(None, description="Snowflake Role")
    db_account: Optional[str] = Field(None, description="Snowflake Account ID")
    db_schema: Optional[str] = Field("public", description="Snowflake/Postgres Schema")

class GenerateRequest(BaseModel):
    question: str = Field(..., description="Natural language question")
    schema_text: str = Field(..., description="Formatted text representation of database schema")
    dialect: str = Field(..., description="SQL Dialect (sqlite, mysql, postgresql, oracle, etc.)")
    provider: Optional[str] = Field(None, description="LLM Provider (gemini, openai)")
    model: Optional[str] = Field(None, description="LLM Model name")

class ExecuteRequest(BaseModel):
    sql_query: str = Field(..., description="SELECT SQL Query to execute")
    db_config: DbConfig = Field(..., description="Target database configuration")
    limit: Optional[int] = Field(100, description="Max rows to return")

class OptimizeRequest(BaseModel):
    sql_query: str = Field(..., description="Generated SQL Query")
    schema_text: str = Field(..., description="Database schema metadata text")
    dialect: str = Field(..., description="SQL Dialect (sqlite, mysql, postgresql, etc.)")
    provider: Optional[str] = Field(None, description="LLM Provider (gemini, openai)")
    model: Optional[str] = Field(None, description="LLM Model name")

# --- ENDPOINTS ---

@app.get("/")
def read_root():
    return {"status": "online", "message": "AI SQL Query Generator API is running."}

@app.post("/api/db/test")
def test_db_connection(config: DbConfig):
    """
    Tests database connectivity with given credentials.
    """
    logger.info(f"Testing database connection for type: {config.db_type}")
    db_mgr = DatabaseManager(config.dict())
    success, msg = db_mgr.test_connection()
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"success": True, "message": msg}

@app.post("/api/db/schema")
def get_db_schema(config: DbConfig):
    """
    Fetches the schema metadata and returns both structured metadata and formatted text.
    """
    logger.info(f"Retrieving schema metadata for database type: {config.db_type}")
    db_mgr = DatabaseManager(config.dict())
    
    # Test connection first
    success, msg = db_mgr.test_connection()
    if not success:
        raise HTTPException(status_code=400, detail=f"Database connection failed: {msg}")
        
    schema_metadata = db_mgr.get_schema_metadata()
    schema_text = db_mgr.get_schema_text(schema_metadata)
    
    return {
        "success": True,
        "metadata": schema_metadata,
        "schema_text": schema_text
    }

@app.post("/api/query/generate")
def generate_sql_query(req: GenerateRequest):
    """
    Translates natural language questions into database-specific SQL queries.
    """
    logger.info(f"Generating SQL query using provider {req.provider or settings.DEFAULT_LLM_PROVIDER}")
    try:
        agent = SQLAgent(provider=req.provider, model=req.model)
        result = agent.generate_sql(
            user_question=req.question,
            schema_text=req.schema_text,
            dialect=req.dialect
        )
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Failed to generate SQL"))
        return result
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error in generate endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/query/execute")
def execute_sql_query(req: ExecuteRequest):
    """
    Executes the validated SQL query on the specified database and returns result rows.
    Only allows read-only (SELECT) statements.
    """
    logger.info(f"Executing SQL query on database: {req.db_config.db_type}")
    db_mgr = DatabaseManager(req.db_config.dict())
    
    result = db_mgr.execute_query(req.sql_query, limit=req.limit)
    if not result.get("success", False):
        raise HTTPException(status_code=400, detail=result.get("error", "SQL Execution failed."))
        
    return result

@app.post("/api/query/optimize")
def optimize_sql_query(req: OptimizeRequest):
    """
    Analyzes SQL query execution against schema and offers performance index recommendations.
    """
    logger.info(f"Optimizing SQL query using provider {req.provider or settings.DEFAULT_LLM_PROVIDER}")
    try:
        agent = SQLAgent(provider=req.provider, model=req.model)
        result = agent.optimize_sql(
            sql_query=req.sql_query,
            schema_text=req.schema_text,
            dialect=req.dialect
        )
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Failed to optimize SQL"))
        return result
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error in optimize endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
