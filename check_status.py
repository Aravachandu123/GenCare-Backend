import mysql.connector
from db import get_db_connection

def check_user(email):
    conn = get_db_connection()
    if not conn:
        print("Failed to connect")
        return
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, email, is_profile_complete FROM users WHERE email = %s", (email,))
    user = cursor.fetchone()
    print(f"User: {user}")
    cursor.close()
    conn.close()

if __name__ == "__main__":
    check_user("san12@gmail.com")
