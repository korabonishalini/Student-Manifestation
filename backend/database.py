import sqlite3
from werkzeug.security import generate_password_hash

# Connect to the database (it will create the file if it doesn't exist)
conn = sqlite3.connect('student_manifestation.db')
cursor = conn.cursor()

# Create users table
cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL
)
''')

# Example: add one test user (hashed password)
username = "testuser"
password = generate_password_hash("testpass")  # secure hashed password

try:
    cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
    conn.commit()
except sqlite3.IntegrityError:
    print("User already exists")

conn.close()
print("Database is ready!")