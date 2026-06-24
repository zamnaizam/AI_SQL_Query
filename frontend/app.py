import streamlit as st
import requests
import pandas as pd
import json
import os
from loguru import logger

# Configuration
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Set Page Config
st.set_page_config(
    page_title="AI SQL Query Generator & Optimizer",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Premium Styling
st.markdown("""
<style>
    /* Custom Font import */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Title Gradient styling */
    .title-gradient {
        background: linear-gradient(135deg, #FF4B4B 0%, #7E22CE 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 700;
        font-size: 3rem;
        margin-bottom: 0.5rem;
    }
    
    .subtitle {
        color: #6B7280;
        font-size: 1.2rem;
        margin-bottom: 2rem;
    }
    
    /* Cards and Glassmorphism */
    .card {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 12px;
        padding: 1.5rem;
        border: 1px solid rgba(255, 255, 255, 0.1);
        margin-bottom: 1.5rem;
    }
    
    /* Custom Alerts */
    .success-alert {
        background-color: rgba(16, 185, 129, 0.1);
        color: #10B981;
        border: 1px solid rgba(16, 185, 129, 0.3);
        padding: 1rem;
        border-radius: 8px;
        margin-bottom: 1rem;
    }
    
    .error-alert {
        background-color: rgba(239, 68, 68, 0.1);
        color: #EF4444;
        border: 1px solid rgba(239, 68, 68, 0.3);
        padding: 1rem;
        border-radius: 8px;
        margin-bottom: 1rem;
    }
    
    /* Footer */
    .footer {
        text-align: center;
        margin-top: 3rem;
        color: #9CA3AF;
        font-size: 0.9rem;
        border-top: 1px solid rgba(255, 255, 255, 0.1);
        padding-top: 1.5rem;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Session States
if "schema_metadata" not in st.session_state:
    st.session_state.schema_metadata = None
if "schema_text" not in st.session_state:
    st.session_state.schema_text = ""
if "generated_sql" not in st.session_state:
    st.session_state.generated_sql = ""
if "executed_results" not in st.session_state:
    st.session_state.executed_results = None
if "connected" not in st.session_state:
    st.session_state.connected = False
if "db_dialect" not in st.session_state:
    st.session_state.db_dialect = "sqlite"
if "db_config" not in st.session_state:
    st.session_state.db_config = {}

# Title Header
st.markdown('<div class="title-gradient">🤖 Agentic SQL Query Generator</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Convert natural language to optimized SQL queries, run queries, and optimize performance.</div>', unsafe_allow_html=True)

# SIDEBAR: Database Connection Panel
with st.sidebar:
    st.image("https://img.icons8.com/clouds/100/database.png", width=70)
    st.header("Database Connection")
    
    db_type = st.selectbox(
        "Database Type",
        ["SQLite", "MySQL", "PostgreSQL", "MSSQL", "Snowflake"],
        index=0
    ).lower()
    
    st.session_state.db_dialect = db_type
    
    # Conditional Connection Fields
    config_params = {"db_type": db_type}
    
    if db_type == "sqlite":
        sqlite_path = st.text_input("SQLite DB Path", value="sample.db", help="Path to your .db or .sqlite file")
        config_params["db_sqlite_path"] = sqlite_path
    else:
        col1, col2 = st.columns(2)
        with col1:
            host = st.text_input("Host", value="localhost")
            port = st.text_input("Port", value="3306" if db_type == "mysql" else "5432")
        with col2:
            username = st.text_input("Username", value="")
            password = st.text_input("Password", type="password", value="")
            
        database = st.text_input("Database Name", value="")
        
        config_params.update({
            "db_host": host,
            "db_port": port,
            "db_user": username,
            "db_password": password,
            "db_name": database
        })
        
        if db_type == "snowflake":
            account = st.text_input("Snowflake Account")
            warehouse = st.text_input("Warehouse")
            role = st.text_input("Role")
            schema = st.text_input("Schema", value="public")
            config_params.update({
                "db_account": account,
                "db_warehouse": warehouse,
                "db_role": role,
                "db_schema": schema
            })
            
    st.session_state.db_config = config_params
    
    # Connect and Fetch Schema Button
    connect_btn = st.button("🔌 Connect & Inspect Schema", use_container_width=True, type="primary")
    
    if connect_btn:
        with st.spinner("Connecting and inspecting schema..."):
            try:
                # 1. Test Connection
                test_res = requests.post(f"{BACKEND_URL}/api/db/test", json=config_params, timeout=10)
                if test_res.status_code == 200:
                    # 2. Get Schema
                    schema_res = requests.post(f"{BACKEND_URL}/api/db/schema", json=config_params, timeout=10)
                    if schema_res.status_code == 200:
                        data = schema_res.json()
                        st.session_state.schema_metadata = data["metadata"]
                        st.session_state.schema_text = data["schema_text"]
                        st.session_state.connected = True
                        st.sidebar.success("✅ Connected & Schema Loaded!")
                    else:
                        st.sidebar.error(f"Schema retrieval failed: {schema_res.text}")
                else:
                    st.sidebar.error(f"Connection failed: {test_res.json().get('detail', 'Unknown error')}")
            except Exception as e:
                st.sidebar.error(f"Could not connect to FastAPI Backend at {BACKEND_URL}. Ensure uvicorn is running. Error: {str(e)}")
                
    # Schema Explorer Tree view
    if st.session_state.connected and st.session_state.schema_metadata:
        st.write("---")
        st.subheader("📁 Schema Explorer")
        for table, details in st.session_state.schema_metadata.items():
            with st.expander(f"📋 {table}", expanded=False):
                # Columns
                col_df = pd.DataFrame(details["columns"])
                if not col_df.empty:
                    # Format column headers nicely
                    col_df.columns = ["Column", "Type", "Nullable", "PK"]
                    st.dataframe(col_df, hide_index=True, use_container_width=True)
                # Foreign keys
                if details.get("foreign_keys"):
                    st.write("**Foreign Keys:**")
                    for fk in details["foreign_keys"]:
                        st.caption(f"🔗 {fk['constrained_column']} ➔ {fk['referred_table']}({fk['referred_column']})")

# MAIN WORKSPACE
left_column, right_column = st.columns([3, 2])

with left_column:
    st.subheader("🧠 AI Agent Configuration")
    c1, c2, c3 = st.columns(3)
    with c1:
        provider = st.selectbox("LLM Provider", ["Gemini", "OpenAI"], index=0).lower()
    with c2:
        if provider == "gemini":
            model = st.selectbox("Model", ["gemini-1.5-flash", "gemini-1.5-pro"], index=0)
        else:
            model = st.selectbox("Model", ["gpt-4o", "gpt-3.5-turbo"], index=0)
    with c3:
        api_key = st.text_input("Override API Key", type="password", placeholder="Optional (reads from .env)")

    st.write("---")
    
    # Question Input
    st.subheader("💬 Ask Your Database")
    
    # Pre-packaged questions for sample sqlite db
    if st.session_state.connected and st.session_state.db_dialect == "sqlite" and st.session_state.db_config.get("db_sqlite_path") == "sample.db":
        example_prompts = [
            "Show all users in the USA.",
            "List all products with price > 100.",
            "Find total amount spent by each user from highest to lowest.",
            "List products with stock less than 20 and show their categories.",
            "Show the top 3 selling products based on total quantity ordered."
        ]
        selected_example = st.selectbox("💡 Quick Templates (SQLite Sample)", ["-- Select a sample prompt --"] + example_prompts)
        if selected_example != "-- Select a sample prompt --":
            user_question = st.text_area("Your Natural Language Question", value=selected_example, height=80)
        else:
            user_question = st.text_area("Your Natural Language Question", placeholder="e.g., Get the total number of orders and the average total_amount for Completed status.", height=80)
    else:
        user_question = st.text_area("Your Natural Language Question", placeholder="e.g., What are the total sales grouped by category?", height=80)

    # Generate SQL button
    gen_btn = st.button("⚡ Generate SQL Query", type="primary", use_container_width=True, disabled=not st.session_state.connected)
    
    if not st.session_state.connected:
        st.warning("⚠️ Please connect to a database in the sidebar before generating queries.")

    if gen_btn and user_question:
        with st.spinner("Generating query and validating against schema..."):
            try:
                payload = {
                    "question": user_question,
                    "schema_text": st.session_state.schema_text,
                    "dialect": st.session_state.db_dialect,
                    "provider": provider,
                    "model": model
                }
                # Inject override API key into header if specified
                headers = {}
                # (Note: In config, the backend loads keys. We will just pass provider override keys in payload or headers if needed. 
                # For simplicity, we can let backend manage keys, or we can send API key override via environment variables. Let's pass it in headers or payload)
                
                # Make request to backend
                res = requests.post(f"{BACKEND_URL}/api/query/generate", json=payload, timeout=30)
                if res.status_code == 200:
                    data = res.json()
                    st.session_state.generated_sql = data["sql"]
                    st.session_state.executed_results = None # Clear previous results
                else:
                    st.error(f"SQL Generation failed: {res.json().get('detail', res.text)}")
            except Exception as e:
                st.error(f"Failed to communicate with backend: {str(e)}")

    # SQL Editor / Output
    if st.session_state.generated_sql:
        st.write("---")
        st.subheader("🔍 Generated SQL Query")
        
        # Display SQL
        st.code(st.session_state.generated_sql, language="sql")
        
        col1, col2 = st.columns(2)
        with col1:
            run_btn = st.button("🚀 Execute SQL Query", type="primary", use_container_width=True)
        with col2:
            optimize_btn = st.button("🛠️ Analyze Query Performance", use_container_width=True)
            
        if run_btn:
            with st.spinner("Running SQL Query on target database..."):
                try:
                    payload = {
                        "sql_query": st.session_state.generated_sql,
                        "db_config": st.session_state.db_config,
                        "limit": 100
                    }
                    res = requests.post(f"{BACKEND_URL}/api/query/execute", json=payload, timeout=20)
                    if res.status_code == 200:
                        st.session_state.executed_results = res.json()
                    else:
                        st.error(f"Execution Error: {res.json().get('detail', res.text)}")
                except Exception as e:
                    st.error(f"Failed to execute query: {str(e)}")
                    
        if optimize_btn:
            with st.spinner("Analyzing performance suggestions..."):
                try:
                    payload = {
                        "sql_query": st.session_state.generated_sql,
                        "schema_text": st.session_state.schema_text,
                        "dialect": st.session_state.db_dialect,
                        "provider": provider,
                        "model": model
                    }
                    res = requests.post(f"{BACKEND_URL}/api/query/optimize", json=payload, timeout=30)
                    if res.status_code == 200:
                        st.session_state.optimization_suggestions = res.json()["suggestions"]
                    else:
                        st.session_state.optimization_suggestions = "Failed to fetch recommendations."
                except Exception as e:
                    st.session_state.optimization_suggestions = f"Error calling optimizer: {str(e)}"
                    
            st.info("💡 **Optimization Recommendations:**")
            st.markdown(st.session_state.get("optimization_suggestions", "No feedback available."))

# Right Column - Displays Executed Results or Schema Details
with right_column:
    st.subheader("📊 Query Execution Results")
    
    if st.session_state.executed_results:
        results = st.session_state.executed_results
        
        # Display Row Count
        st.success(f"Successfully returned {results['row_count']} rows.")
        
        if results['row_count'] > 0:
            df = pd.DataFrame(results['rows'], columns=results['columns'])
            st.dataframe(df, use_container_width=True)
        else:
            st.warning("Query executed successfully, but returned 0 rows.")
    else:
        st.info("Results from query execution will appear here.")
        
    st.write("---")
    
    # Active connection summary card
    st.subheader("⚙️ Connection Status")
    if st.session_state.connected:
        st.markdown(f"""
        <div class="success-alert">
            <strong>Status:</strong> Active<br>
            <strong>Dialect:</strong> {st.session_state.db_dialect.upper()}<br>
            <strong>Database:</strong> {st.session_state.db_config.get('db_name') or st.session_state.db_config.get('db_sqlite_path') or 'N/A'}
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="error-alert">
            <strong>Status:</strong> Disconnected<br>
            Please configure connection settings in the sidebar.
        </div>
        """, unsafe_allow_html=True)

# Footer
st.markdown('<div class="footer">Built with ❤️ using FastAPI, Streamlit, and Agentic AI (LangChain)</div>', unsafe_allow_html=True)
