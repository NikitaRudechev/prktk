import bcrypt


def hash_password(password: str) -> str:
    # bcrypt учитывает не больше 72 байт; длину проверяет вызывающий код
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    encoded = password.encode()
    return len(encoded) <= 72 and bcrypt.checkpw(encoded, password_hash.encode())
