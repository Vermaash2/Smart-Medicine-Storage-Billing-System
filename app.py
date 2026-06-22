from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
from datetime import datetime

app = Flask(__name__, template_folder='template')
app.secret_key = 'super_secret_key_for_medicine_system'

def get_db_connection():
    conn = sqlite3.connect('medicine.db')
    conn.row_factory = sqlite3.Row  
    return conn

def init_db():
    conn = get_db_connection()
    # Medicines Table mein ab PRICE bhi store hoga
    conn.execute('''
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            company TEXT NOT NULL,
            expiry_date TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL DEFAULT 0.0,  -- Naya Feature: Price/Keemat
            location TEXT NOT NULL
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ---- AUTHENTICATION ROUTES ----
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password)).fetchone()
        conn.close()
        if user:
            session['user'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error="Invalid Username or Password!")
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
            conn.commit()
            conn.close()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template('register.html', error="Username already exists!")
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

# ---- MEDICINE SYSTEM ROUTES ----
@app.route('/')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    medicines = conn.execute('SELECT * FROM medicines').fetchall()
    
    today = datetime.today().strftime('%Y-%m-%d')
    
    total_medicines = 0
    expired_count = 0
    low_stock_count = 0
    grand_total_value = 0.0  # Poore gym/store ki kul keemat calculation ke liye
    
    # Custom list banayenge jismein row-wise total price calculate ho sake
    med_list = []
    for med in medicines:
        med_dict = dict(med)
        row_total = med['quantity'] * med['price'] # Ek dawa ka kul paisa
        med_dict['row_total'] = row_total
        med_list.append(med_dict)
        
        total_medicines += med['quantity']
        grand_total_value += row_total
        
        if med['expiry_date'] < today:
            expired_count += 1
        if med['quantity'] <= 5:
            low_stock_count += 1
            
    conn.close()
    return render_template('index.html', medicines=med_list, today=today, 
                           total=total_medicines, expired=expired_count, low_stock=low_stock_count, 
                           grand_total=grand_total_value, username=session['user'])

@app.route('/add', methods=['GET', 'POST'])
def add_medicine():
    if 'user' not in session:
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        name = request.form['name']
        company = request.form['company']
        expiry_date = request.form['expiry_date']
        quantity = int(request.form['quantity'])
        price = float(request.form['price'])  # Price capture kiya
        location = request.form['location']
        
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO medicines (name, company, expiry_date, quantity, price, location)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (name, company, expiry_date, quantity, price, location))
        conn.commit()
        conn.close()
        return redirect(url_for('dashboard'))
        
    return render_template('add_medicine.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_medicine(id):
    if 'user' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    if request.method == 'POST':
        name = request.form['name']
        company = request.form['company']
        expiry_date = request.form['expiry_date']
        quantity = int(request.form['quantity'])
        price = float(request.form['price'])
        location = request.form['location']
        
        conn.execute('''
            UPDATE medicines 
            SET name = ?, company = ?, expiry_date = ?, quantity = ?, price = ?, location = ?
            WHERE id = ?
        ''', (name, company, expiry_date, quantity, price, location, id))
        conn.commit()
        conn.close()
        return redirect(url_for('dashboard'))
        
    medicine = conn.execute('SELECT * FROM medicines WHERE id = ?', (id,)).fetchone()
    conn.close()
    return render_template('edit_medicine.html', medicine=medicine)

# ---- NEW ROUTE: SELL STOCK CONFIRM ----
@app.route('/sell/<string:name>', methods=['POST'])
def sell_medicine(name):
    if 'user' not in session:
        return redirect(url_for('login'))
        
    sell_qty = int(request.form['sell_qty'])
    
    conn = get_db_connection()
    # Pehle current quantity pata karo
    med = conn.execute('SELECT quantity FROM medicines WHERE name = ?', (name,)).fetchone()
    
    if med:
        new_qty = med['quantity'] - sell_qty
        if new_qty <= 0:
            # Agar stock khatam ho gaya toh dawa delete kar do ya 0 set karo
            conn.execute('DELETE FROM medicines WHERE name = ?', (name,))
        else:
            # Baaki bacha stock update karo
            conn.execute('UPDATE medicines SET quantity = ? WHERE name = ?', (new_qty, name))
        conn.commit()
        
    conn.close()
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    # Host allow kiya taaki phone par bhi chale bina vscode ke
    app.run(host='0.0.0.0', port=5000, debug=True)