import os
import re
from loguru import logger
import sqlparse

# Config import
from backend.config import settings

class SQLAgent:
    def __init__(self, provider: str = None, model: str = None):
        """
        Initializes the LLM provider for SQL generation.
        provider: 'gemini' or 'openai' (falls back to config default)
        model: specific model name (falls back to config default)
        """
        self.provider = (provider or settings.DEFAULT_LLM_PROVIDER).lower()
        self.model = model or settings.DEFAULT_LLM_MODEL
        self.llm = self._init_llm()

    def _init_llm(self):
        """
        Initializes the appropriate Chat Model based on the provider.
        """
        if self.provider == "openai":
            if not settings.OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY is not set in environment variables.")
            from langchain_openai import ChatOpenAI
            logger.info(f"Initializing OpenAI Chat Model: {self.model}")
            return ChatOpenAI(
                model=self.model,
                temperature=0.0,
                openai_api_key=settings.OPENAI_API_KEY
            )
            
        elif self.provider == "gemini":
            # LangChain Gemini uses GOOGLE_API_KEY
            api_key = settings.GEMINI_API_KEY
            if not api_key:
                # Try fallback standard name
                api_key = os.getenv("GOOGLE_API_KEY", "")
                
            if not api_key:
                raise ValueError("GEMINI_API_KEY (or GOOGLE_API_KEY) is not set in environment variables.")
                
            # Set environment variable because LangChain Google GenAI client looks for GOOGLE_API_KEY
            os.environ["GOOGLE_API_KEY"] = api_key
            
            from langchain_google_genai import ChatGoogleGenerativeAI
            logger.info(f"Initializing Google Gemini Chat Model: {self.model}")
            return ChatGoogleGenerativeAI(
                model=self.model,
                temperature=0.0,
                google_api_key=api_key
            )
            
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")

    def clean_sql(self, sql_text: str) -> str:
        """
        Removes markdown wrappers (```sql ... ```) and formatting from generated SQL text.
        """
        # Remove markdown code block if present
        cleaned = re.sub(r"```sql\s*", "", sql_text, flags=re.IGNORECASE)
        cleaned = re.sub(r"```\s*", "", cleaned)
        cleaned = cleaned.strip()
        # Parse and format the query
        try:
            return sqlparse.format(cleaned, reindent=True, keyword_case='upper')
        except Exception:
            return cleaned

    def generate_sql(self, user_question: str, schema_text: str, dialect: str) -> dict:
        """
        Translates a natural language question into SQL using the target schema.
        """
        prompt = f"""You are a senior data analyst and expert SQL writer.
Your job is to translate a natural language question into a syntactically correct and highly optimized SQL query for a {dialect} database.

Target database schema:
{schema_text}

Question:
{user_question}

Instructions:
1. Return ONLY the executable SQL query. Do not include any explanations, markdown code blocks (like ```sql), or other text.
2. Use ONLY the tables and columns present in the schema.
3. Be careful to check column types (e.g., comparing string with string, integer with integer).
4. If joining tables, use explicit JOIN syntax with aliases.
5. Do not include comments inside the SQL code.
"""
        try:
            # Generate initial SQL
            response = self.llm.invoke(prompt)
            raw_sql = response.content if hasattr(response, "content") else str(response)
            sql_query = self.clean_sql(raw_sql)
            
            # Self-Correction Pass
            corrected_sql = self.self_correct_sql(sql_query, schema_text, dialect)
            
            return {
                "success": True,
                "sql": corrected_sql,
                "raw_generated": sql_query
            }
        except Exception as e:
            logger.error(f"SQL Generation Error: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }

    def self_correct_sql(self, sql_query: str, schema_text: str, dialect: str) -> str:
        """
        Performs a validation and self-correction pass over the generated SQL.
        """
        prompt = f"""You are a SQL validator and quality engineer.
Review the following generated SQL query against the provided schema for a {dialect} database:

Schema:
{schema_text}

Generated Query:
{sql_query}

Verify:
- Are all tables and columns referenced in the query present in the schema?
- Are the JOIN keys correct?
- Is the syntax correct for {dialect}?

If the query is valid and matches the schema, output the query unchanged.
If there are errors, correct them and output ONLY the corrected SQL query. Do not add explanations or markdown blocks (like ```sql).
"""
        try:
            response = self.llm.invoke(prompt)
            raw_corrected = response.content if hasattr(response, "content") else str(response)
            return self.clean_sql(raw_corrected)
        except Exception as e:
            logger.warning(f"Self-correction pass failed, returning original SQL. Error: {str(e)}")
            return sql_query

    def optimize_sql(self, sql_query: str, schema_text: str, dialect: str) -> dict:
        """
        Analyzes the SQL query and schema to suggest optimization tips (e.g., indices).
        """
        prompt = f"""You are a senior database administrator and performance expert.
Analyze the following SQL query and database schema for {dialect}:

Schema:
{schema_text}

SQL Query:
{sql_query}

Provide up to 3 concrete suggestions to improve the performance of this query. 
For example, suggest specific columns to index, query structure modifications, or execution path warnings.
Format your response as a bulleted markdown list. Be concise. If the query is already optimal, state that it looks efficient.
"""
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            return {
                "success": True,
                "suggestions": content.strip()
            }
        except Exception as e:
            logger.error(f"Optimization Analysis Error: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
