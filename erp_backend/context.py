"""Contexto de execução do backend (usuário atual), desacoplado do frontend."""
_current_user = None


def set_current_user(user):
    global _current_user
    _current_user = user


def get_current_user():
    return _current_user


def set_current_user_id(user_id):
    global _current_user
    if user_id is None:
        _current_user = None
    elif not _current_user or _current_user.get('id') != user_id:
        _current_user = {'id': user_id}


def get_current_user_id():
    return _current_user.get('id') if _current_user else None
