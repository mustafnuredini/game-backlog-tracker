from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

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
