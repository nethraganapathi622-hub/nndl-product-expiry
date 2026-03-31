from flask import Flask, request, jsonify, render_template, g
import sqlite3
import os
import random
from datetime import datetime, timedelta
import nndl_inference
import base64
import cv2
import numpy as np
import easyocr
import re

app = Flask(__name__)
reader = easyocr.Reader(['en'])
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

def extract_expiry(text):
    patterns = [
        r"(EXP|Expiry|Use Before)[^\d]*(\d{2}/\d{2}/\d{4})",
        r"(EXP|Expiry|Use Before)[^\d]*(\d{2}/\d{4})",
        r"\d{2}/\d{2}/\d{4}",
        r"\d{2}/\d{4}"
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            return m.group(2) if len(m.groups()) > 1 else m.group(0)
    return None

@app.route('/scan', methods=['POST'])
def scan_expiry():
    data = request.json

    try:
        # Decode image
        image_data = base64.b64decode(data['image'])
        np_arr = np.frombuffer(image_data, np.uint8)
        img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

# Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

# Increase contrast
        gray = cv2.convertScaleAbs(gray, alpha=2, beta=20)

# Blur to reduce noise
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

# Threshold (makes text clearer)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)

# Use this for OCR
        results = reader.readtext(thresh)

        # OCR
        results = reader.readtext(img)
        text = " ".join([r[1] for r in results])
        print("OCR TEXT:", text)
        print("OCR TEXT:", text)

        expiry = extract_expiry(text)

        if not expiry:
            return jsonify({"found": False})

        # Convert expiry → standard format
        try:
            if len(expiry) == 7:  # MM/YYYY
                expiry_date = datetime.strptime(expiry, "%m/%Y").strftime("%Y-%m-%d")
            elif len(expiry) == 10:  # DD/MM/YYYY
                expiry_date = datetime.strptime(expiry, "%d/%m/%Y").strftime("%Y-%m-%d")
            else:
                expiry_date = expiry
        except:
            expiry_date = expiry

        # Dummy values (you can improve later)
        category_id = random.randint(0, 5)
        temp = round(random.uniform(2, 25), 1)
        humidity = round(random.uniform(30, 70), 1)

        days_to_expiry = max(0, (datetime.strptime(expiry_date, "%Y-%m-%d") - datetime.now()).days)

        # Use YOUR NNDL model 🔥
        risk = nndl_inference.predict_risk(
            category_id=category_id,
            temp=temp,
            humidity=humidity,
            days_to_expiry=days_to_expiry
        )

        cat_name = ["Dairy", "Meat", "Produce", "Bakery", "Frozen", "Canned Goods"][category_id]

        # SAVE TO DATABASE ✅
        db = get_db()
        cursor = db.cursor()
        cursor.execute('''
            INSERT INTO products (name, category_id, category_name, temp, humidity, expiry_date, spoilage_risk)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            "Scanned Product",
            category_id,
            cat_name,
            temp,
            humidity,
            expiry_date,
            round(risk, 2)
        ))
        db.commit()

        return jsonify({
            "found": True,
            "product": "Scanned Product",
            "expiry": expiry_date,
            "category": cat_name,
            "confidence": 80
        })

    except Exception as e:
        print("ERROR:", e)
        return jsonify({"found": False, "error": str(e)})