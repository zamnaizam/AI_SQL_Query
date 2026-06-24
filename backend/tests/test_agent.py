from backend.agent import SQLAgent
from backend.config import settings

def test_sql_agent():
    print("Testing SQL Agent...")
    print(f"Default LLM Provider: {settings.DEFAULT_LLM_PROVIDER}")
    print(f"Default LLM Model: {settings.DEFAULT_LLM_MODEL}")
    
    # Check keys
    if not settings.OPENAI_API_KEY and not settings.GEMINI_API_KEY:
        print("\n[WARNING] Neither OPENAI_API_KEY nor GEMINI_API_KEY is configured in your .env file.")
        print("Please configure at least one of these keys before running LLM-dependent tests.")
        return
        
    try:
        agent = SQLAgent()
        
        schema_text = """
Table: users
  Columns:
    - id (INTEGER) (Primary Key)
    - name (TEXT)
    - email (TEXT) (Unique)
    - country (TEXT)
Table: orders
  Columns:
    - id (INTEGER) (Primary Key)
    - user_id (INTEGER) REFERENCES users(id)
    - total_amount (REAL)
    - status (TEXT)
"""
        question = "Show the total amount spent by users in Canada"
        dialect = "sqlite"
        
        print(f"\nPrompting Agent with: '{question}'...")
        res = agent.generate_sql(question, schema_text, dialect)
        
        print(f"Success: {res['success']}")
        if res['success']:
            print(f"Generated SQL:\n{res['sql']}")
            
            # Test optimizer
            print("\nTesting Optimizer...")
            opt_res = agent.optimize_sql(res['sql'], schema_text, dialect)
            print(f"Optimization Suggestions:\n{opt_res.get('suggestions', 'No suggestions')}")
        else:
            print(f"Error: {res.get('error')}")
            
    except Exception as e:
        print(f"An error occurred during agent testing: {str(e)}")

if __name__ == "__main__":
    test_sql_agent()
