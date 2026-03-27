import sys
import os

sys.path.append('.') 
from db import get_db_connection
from werkzeug.security import generate_password_hash

def main():
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return
        
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, password FROM users")
    users = cursor.fetchall()
    
    updated_count = 0
    for user in users:
        pwd = user['password']
        if pwd.startswith('scrypt:'):
            print(f"WARNING: User ID {user['id']} uses 'scrypt' which is NOT supported in this environment.")
            continue
            
        if not (pwd.startswith('scrypt:') or pwd.startswith('pbkdf2:')):
            hashed_pwd = generate_password_hash(pwd, method='pbkdf2:sha256')
            update_cursor = conn.cursor()
            update_cursor.execute("UPDATE users SET password = %s WHERE id = %s", (hashed_pwd, user['id']))
            conn.commit()
            update_cursor.close()
            updated_count += 1
            print(f"Updated password for user ID {user['id']}")
            
    cursor.close()
    conn.close()
    print(f"Total users updated: {updated_count}")
    
if __name__ == "__main__":
    main()
