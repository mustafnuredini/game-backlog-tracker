from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from database import create_user, DB_PATH

ph = PasswordHasher()


def hash_password(password):
    hashed_password = ph.hash(password)
    return hashed_password


def verify_password(password, hashed_password):
    try:
        ph.verify(hashed_password, password)

    except VerifyMismatchError:
        return False

    except InvalidHashError:
        return False

    return True


def register_user(username, email, password, db_path=DB_PATH):
    hashed_password = hash_password(password)
    return create_user(username, email, hashed_password, db_path=db_path)
