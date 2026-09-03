from ..utils.db import fetchall, execute, fetchone
from .auth_service import hash_password

def get_technicians():
    """Retorna uma lista de todos os usuários com o perfil 'mecanico'."""
    sql = "SELECT id, username, commission_rate FROM users WHERE profile = 'mecanico' ORDER BY username"
    return fetchall(sql)

def get_all_users(search_term=""):
    sql = "SELECT id, username, profile, commission_rate FROM users"
    params = ()
    if search_term:
        sql += " WHERE username LIKE ?"
        params = (f"%{search_term}%",)
    sql += " ORDER BY username"
    return fetchall(sql, params)

def create_or_update_user(user_data, user_id=None):
    username = user_data.get('username')
    profile = user_data.get('profile')
    commission_rate = user_data.get('commission_rate', 0.0)
    password = user_data.get('password', '')

    if user_id:
        if password:
            hashed = hash_password(password)
            sql = "UPDATE users SET username=?, profile=?, commission_rate=?, password_hash=? WHERE id=?"
            return execute(sql, (username, profile, commission_rate, hashed, user_id))
        else:
            sql = "UPDATE users SET username=?, profile=?, commission_rate=? WHERE id=?"
            return execute(sql, (username, profile, commission_rate, user_id))
    else:
        hashed = hash_password(password or '123')
        sql = "INSERT INTO users (username, password_hash, profile, commission_rate) VALUES (?, ?, ?, ?)"
        return execute(sql, (username, hashed, profile, commission_rate))

def delete_user(user_id):
    return execute("DELETE FROM users WHERE id = ?", (user_id,))