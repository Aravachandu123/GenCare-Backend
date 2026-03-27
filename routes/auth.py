from flask import Blueprint, request, jsonify
from db import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.json
    full_name = data.get('full_name')
    email = data.get('email')
    password = data.get('password')
    phone = data.get('phone')

    if not all([full_name, email, password]):
        return jsonify({'error': 'Missing required fields'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Check if email exists
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            return jsonify({'error': 'Email already registered'}), 409

        # Storing hashed password
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
        cursor.execute(
            "INSERT INTO users (full_name, email, password, phone) VALUES (%s, %s, %s, %s)",
            (full_name, email, hashed_password, phone)
        )
        conn.commit()
        user_id = cursor.lastrowid
        
        # Initialize empty lifestyle entry
        cursor.execute("INSERT INTO lifestyle (user_id) VALUES (%s)", (user_id,))
        conn.commit()
        
        return jsonify({'message': 'User registered successfully', 'user_id': user_id}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        # Check credential (hashed or fallback to plaintext)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        
        if user:
            is_valid_pwd = False
            try:
                # Werkzeug hashes start with 'scrypt:' or 'pbkdf2:'
                if user['password'].startswith('scrypt:') or user['password'].startswith('pbkdf2:'):
                    is_valid_pwd = check_password_hash(user['password'], password)
                else:
                    is_valid_pwd = (user['password'] == password)
            except AttributeError as ae:
                if "scrypt" in str(ae):
                    return jsonify({
                        'error': 'Incompatible password format',
                        'message': 'Your account uses an older secure format not supported by this server. Please use "Forgot password" to reset it.'
                    }), 403
                raise ae
                
            if is_valid_pwd:
                is_complete = bool(user['is_profile_complete'])
                
                # Intelligent check: If false, check if they actually have data (from app or previous session)
                if not is_complete:
                    try:
                        # Check lifestyle
                        cursor.execute("SELECT id FROM lifestyle WHERE user_id = %s AND activity_level IS NOT NULL LIMIT 1", (user['id'],))
                        has_lifestyle = cursor.fetchone() is not None
                        cursor.fetchall() # Consume remaining results
                        
                        # Check family
                        cursor.execute("SELECT id FROM family_health WHERE user_id = %s LIMIT 1", (user['id'],))
                        has_family = cursor.fetchone() is not None
                        cursor.fetchall() # Consume remaining results
                        
                        if has_lifestyle and has_family and user['age'] and user['gender']:
                            is_complete = True
                            # Auto-update DB for future logins
                            cursor.execute("UPDATE users SET is_profile_complete = TRUE WHERE id = %s", (user['id'],))
                            conn.commit()
                            print(f"DEBUG: Auto-marked user {user['id']} as complete during login")
                    except Exception as e:
                        print(f"DEBUG: Completion check failed: {e}")

                return jsonify({
                    'message': 'Login successful',
                    'user': {
                        'id': user['id'],
                        'full_name': user['full_name'],
                        'email': user['email'],
                        'phone': user['phone'],
                        'age': user['age'],
                        'gender': user['gender'],
                        'blood_type': user['blood_type'],
                        'is_profile_complete': is_complete
                    }
                }), 200
            else:
                return jsonify({'error': 'Invalid credentials'}), 401
        else:
            return jsonify({'error': 'Invalid credentials'}), 401
    finally:
        cursor.close()
        conn.close()

@auth_bp.route('/complete_profile', methods=['POST'])
def complete_profile():
    data = request.json
    user_id = data.get('user_id')
    email = data.get('email')

    if not user_id and not email:
        return jsonify({'error': 'Missing user_id or email'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500

    cursor = conn.cursor()
    try:
        if user_id:
            print(f"DEBUG: Marking user_id {user_id} as complete")
            cursor.execute("UPDATE users SET is_profile_complete = TRUE WHERE id = %s", (user_id,))
        else:
            print(f"DEBUG: Marking email {email} as complete")
            cursor.execute("UPDATE users SET is_profile_complete = TRUE WHERE email = %s", (email,))
        
        conn.commit()
        
        if cursor.rowcount == 0:
             return jsonify({'error': 'User not found'}), 404

        return jsonify({'message': 'Profile marked as complete'}), 200
    except Exception as e:
        print(f"DEBUG ERROR in complete_profile: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    data = request.json
    email = data.get('email')
    new_password = data.get('new_password')

    if not email or not new_password:
        return jsonify({'error': 'Missing email or new_password'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        # Check current password
        cursor.execute("SELECT password FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()

        if not user:
            return jsonify({'error': 'User not found'}), 404

        is_same = False
        if user['password'].startswith('scrypt:') or user['password'].startswith('pbkdf2:'):
            is_same = check_password_hash(user['password'], new_password)
        else:
            is_same = (user['password'] == new_password)

        if is_same:
            return jsonify({'error': 'New password cannot be the same as the old password'}), 400

        # Update password
        hashed_password = generate_password_hash(new_password, method='pbkdf2:sha256')
        cursor.execute("UPDATE users SET password = %s WHERE email = %s", (hashed_password, email))
        conn.commit()

        return jsonify({'message': 'Password reset successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conn.close()
