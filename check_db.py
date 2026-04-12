import sqlite3

conn = sqlite3.connect("users.db")
c = conn.cursor()

print("=== USERS TABLE ===")
for row in c.execute("SELECT id, username, password, role FROM users"):
    print(row)

conn.close()