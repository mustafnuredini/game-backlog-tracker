import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv

load_dotenv()

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")


def create_access_token(user_id: int):
    now = datetime.now(timezone.utc)
    expired = now + timedelta(minutes=30)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expired,
    }
    encoded_token = jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")
    return encoded_token
