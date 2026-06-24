import sqlite3
import os
from datetime import datetime, timedelta
import random

def create_sample_database(db_path="sample.db"):
    print(f"Creating sample database at: {db_path}...")
    
    if os.path.exists(db_path):
        os.remove(db_path)
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. Create Users Table
    cursor.execute("""
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        country TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 2. Create Products Table
    cursor.execute("""
    CREATE TABLE products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL,
        stock INTEGER NOT NULL
    )
    """)
    
    # 3. Create Orders Table
    cursor.execute("""
    CREATE TABLE orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        order_date TIMESTAMP,
        total_amount REAL,
        status TEXT,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """)
    
    # 4. Create Order Items Table
    cursor.execute("""
    CREATE TABLE order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        product_id INTEGER,
        quantity INTEGER,
        unit_price REAL,
        FOREIGN KEY (order_id) REFERENCES orders (id),
        FOREIGN KEY (product_id) REFERENCES products (id)
    )
    """)
    
    # Insert Mock Users
    users_data = [
        ("Alice Smith", "alice@example.com", "USA"),
        ("Bob Jones", "bob@example.com", "Canada"),
        ("Charlie Brown", "charlie@example.com", "UK"),
        ("Diana Prince", "diana@example.com", "USA"),
        ("Evan Wright", "evan@example.com", "Australia"),
        ("Fiona Gallagher", "fiona@example.com", "Ireland"),
        ("George Costanza", "george@example.com", "USA"),
        ("Hannah Abbott", "hannah@example.com", "UK")
    ]
    for name, email, country in users_data:
        # random date in the last 100 days
        created_date = datetime.now() - timedelta(days=random.randint(10, 100))
        cursor.execute("INSERT INTO users (name, email, country, created_at) VALUES (?, ?, ?, ?)", 
                       (name, email, country, created_date.strftime("%Y-%m-%d %H:%M:%S")))
        
    # Insert Mock Products
    products_data = [
        ("Laptop Pro", "Electronics", 1200.00, 15),
        ("Smartphone X", "Electronics", 800.00, 30),
        ("Wireless Earbuds", "Electronics", 150.00, 100),
        ("Coffee Maker", "Home Appliances", 99.99, 20),
        ("Blender 3000", "Home Appliances", 79.50, 25),
        ("Ergonomic Office Chair", "Furniture", 250.00, 12),
        ("Desk Lamp", "Furniture", 35.00, 50),
        ("Running Shoes", "Apparel", 120.00, 40),
        ("Leather Wallet", "Apparel", 45.00, 60)
    ]
    for name, category, price, stock in products_data:
        cursor.execute("INSERT INTO products (name, category, price, stock) VALUES (?, ?, ?, ?)", 
                       (name, category, price, stock))
        
    # Insert Mock Orders and Order Items
    conn.commit()
    
    # Retrieve product prices and IDs
    cursor.execute("SELECT id, price FROM products")
    products = cursor.fetchall()
    
    # Retrieve user IDs
    cursor.execute("SELECT id FROM users")
    user_ids = [row[0] for row in cursor.fetchall()]
    
    # Generate 15 orders
    statuses = ["Completed", "Processing", "Shipped", "Pending"]
    for i in range(1, 16):
        user_id = random.choice(user_ids)
        order_date = datetime.now() - timedelta(days=random.randint(1, 30))
        status = random.choice(statuses)
        
        # Insert temporary order
        cursor.execute("INSERT INTO orders (user_id, order_date, total_amount, status) VALUES (?, ?, ?, ?)", 
                       (user_id, order_date.strftime("%Y-%m-%d %H:%M:%S"), 0.0, status))
        order_id = cursor.lastrowid
        
        # Generate 1 to 3 items per order
        num_items = random.randint(1, 3)
        chosen_products = random.sample(products, num_items)
        total_amount = 0.0
        
        for prod_id, price in chosen_products:
            qty = random.randint(1, 3)
            cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                           (order_id, prod_id, qty, price))
            total_amount += price * qty
            
        # Update total amount of the order
        cursor.execute("UPDATE orders SET total_amount = ? WHERE id = ?", (total_amount, order_id))
        
    conn.commit()
    conn.close()
    print("Sample database created successfully!")

if __name__ == "__main__":
    create_sample_database()
