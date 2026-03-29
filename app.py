from flask import Flask, request, jsonify, render_template, g
import sqlite3
import os
import random
from datetime import datetime, timedelta
import nndl_inference

app = Flask(__name__)
DATABASE = os.path.join(os.path.dirname(__file__), 'products.db')

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    """Initializes the database and seeds it with synthetic data if empty."""
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        
        # Create table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category_id INTEGER NOT NULL,
                category_name TEXT NOT NULL,
                temp REAL NOT NULL,
                humidity REAL NOT NULL,
                expiry_date TEXT NOT NULL,
                spoilage_risk REAL NOT NULL
            )
        ''')
        
        # Check if DB is empty
        cursor.execute('SELECT COUNT(*) FROM products')
        if cursor.fetchone()[0] == 0:
            print("Seeding database with synthetic data...")
            categories = ["Dairy", "Meat", "Produce", "Bakery", "Frozen", "Canned Goods"]
            products = [
                ("Organic Whole Milk", 0, "Dairy", random.uniform(2.0, 6.0), random.uniform(50.0, 70.0), random.randint(2, 10)),
                ("Fresh Ground Beef", 1, "Meat", random.uniform(0.0, 5.0), random.uniform(50.0, 65.0), random.randint(1, 4)),
                ("Crisp Apples", 2, "Produce", random.uniform(4.0, 15.0), random.uniform(80.0, 95.0), random.randint(10, 30)),
                ("Sourdough Bread", 3, "Bakery", random.uniform(18.0, 25.0), random.uniform(40.0, 60.0), random.randint(2, 7)),
                ("Frozen Peas", 4, "Frozen", random.uniform(-20.0, -10.0), random.uniform(20.0, 40.0), random.randint(180, 365)),
                ("Canned Black Beans", 5, "Canned Goods", random.uniform(15.0, 25.0), random.uniform(30.0, 50.0), random.randint(300, 700))
            ]
            
            for p in products:
                name, cat_id, cat_name, temp, hum, days_to_expiry = p
                exp_date = (datetime.now() + timedelta(days=days_to_expiry)).strftime("%Y-%m-%d")
                
                # Get initial Spoilage Risk from the NNDL Model
                risk = nndl_inference.predict_risk(cat_id, temp, hum, days_to_expiry)
                
                cursor.execute('''
                    INSERT INTO products (name, category_id, category_name, temp, humidity, expiry_date, spoilage_risk)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (name, cat_id, cat_name, round(temp, 1), round(hum, 1), exp_date, round(risk, 2)))
        
        db.commit()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/products', methods=['GET'])
def get_products():
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT * FROM products ORDER BY id DESC')
    rows = cursor.fetchall()
    
    products = []
    for row in rows:
        products.append({
            "id": row['id'],
            "name": row['name'],
            "category_id": row['category_id'],
            "category_name": row['category_name'],
            "temp": row['temp'],
            "humidity": row['humidity'],
            "expiry_date": row['expiry_date'],
            "spoilage_risk": row['spoilage_risk']
        })
    # Reverse to keep the expected order matching before
    return jsonify(list(reversed(products)))

@app.route('/api/products', methods=['POST'])
def add_product():
    data = request.json
    try:
        expiry = datetime.strptime(data['expiry_date'], "%Y-%m-%d")
        days_to_expiry = (expiry - datetime.now()).days
    except ValueError:
        days_to_expiry = 30
        
    risk = nndl_inference.predict_risk(
        category_id=int(data['category_id']),
        temp=float(data['temp']),
        humidity=float(data['humidity']),
        days_to_expiry=max(0, days_to_expiry)
    )

    cat_name = ["Dairy", "Meat", "Produce", "Bakery", "Frozen", "Canned Goods"][min(5, max(0, int(data['category_id'])))]
    
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        INSERT INTO products (name, category_id, category_name, temp, humidity, expiry_date, spoilage_risk)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        data['name'], 
        int(data['category_id']), 
        cat_name, 
        float(data['temp']), 
        float(data['humidity']), 
        data['expiry_date'], 
        risk
    ))
    db.commit()
    
    return jsonify({"success": True, "id": cursor.lastrowid}), 201

@app.route('/api/predict', methods=['POST'])
def predict_spoilage():
    data = request.json
    risk = nndl_inference.predict_risk(
        category_id=int(data.get('category_id', 0)),
        temp=float(data.get('temp', 20.0)),
        humidity=float(data.get('humidity', 50.0)),
        days_to_expiry=float(data.get('days_to_expiry', 10.0))
    )
    return jsonify({"risk_percentage": risk})

@app.route('/scan')
def scan_page():
    """Route to serve the OCR Camera Scanner page."""
    return render_template('scan.html')

if __name__ == '__main__':
    # Initialize DB before running
    init_db()
    
    app.run(debug=True, port=5000)
