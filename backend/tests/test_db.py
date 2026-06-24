from backend.database import DatabaseManager

def test_sqlite_connection():
    config = {
        "db_type": "sqlite",
        "db_sqlite_path": "sample.db"
    }
    
    db_mgr = DatabaseManager(config)
    success, msg = db_mgr.test_connection()
    print("Testing connection...")
    print(f"Success: {success}, Message: {msg}")
    assert success is True
    
    print("\nFetching schema metadata...")
    schema = db_mgr.get_schema_metadata()
    print(f"Tables found: {list(schema.keys())}")
    assert "users" in schema
    assert "products" in schema
    assert "orders" in schema
    assert "order_items" in schema
    
    print("\nFetching schema text:")
    schema_text = db_mgr.get_schema_text(schema)
    print(schema_text)
    
    print("\nTesting read-only execution...")
    result = db_mgr.execute_query("SELECT COUNT(*) as count FROM users")
    print(f"Result: {result}")
    assert result["success"] is True
    assert result["rows"][0]["count"] == 8
    
    print("\nTesting read-only execution security block...")
    bad_result = db_mgr.execute_query("DROP TABLE users")
    print(f"Security block response: {bad_result}")
    assert bad_result["success"] is False
    assert "Security validation failed" in bad_result["error"]
    
    print("\nAll database tests passed successfully!")

if __name__ == "__main__":
    test_sqlite_connection()
