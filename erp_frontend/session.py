from erp_backend import context as _ctx

_current_user = None

def set_current_user(user: dict):
    """Define o usuário atualmente logado na sessão."""
    global _current_user
    _current_user = user
    _ctx.set_current_user(user)
    _ctx.set_current_user_id(user.get('id') if isinstance(user, dict) else None)

def get_current_user():
    """Retorna o dicionário completo do usuário logado."""
    return _current_user

def get_current_user_id() -> int | None:
    """Retorna apenas o ID do usuário logado."""
    if _current_user:
        return _current_user.get('id')
    return None

def clear_session():
    """Limpa a sessão do usuário (logout)."""
    global _current_user
    _current_user = None
    _ctx.set_current_user(None)
    _ctx.set_current_user_id(None)
