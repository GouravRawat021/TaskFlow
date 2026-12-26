import jwt,secrets,hashlib
from pwdlib import PasswordHash
from datetime import datetime,timezone,timedelta
from app.core.config import get_settings

settings = get_settings()

signing = "HS256"

password_Hasher = PasswordHash.recommended()

def hash_password (password = str ):
    hashed = password_Hasher.hash(password)
    return hashed

def verify_password(password,hashed):
    verify = password_Hasher.verify(password,hashed)
    return verify

def create_access_token(id = str):
    time = datetime.now(timezone.utc)
    payload = {
        "sub" : id,
        "type":"access",
        "iat" : time,
        "exp" : time + timedelta(settings.ACCESS_TOKEN_EXPIRE_MINUTE)
    }
    token_string = jwt.encode(payload,settings.SECRET_KEY, algorithm=signing)
    return token_string

def decode_token(token_string:str):
    token = jwt.decode(token_string,settings.SECRET_KEY,algorithms=[signing])
    return token

def generate_refresh_token():
    reset_token = secrets.token_urlsafe(48)
    return reset_token

def hash_refresh_token(token):
    reset_token = hashlib.sha256(token.encode()).hexdigest()
    return reset_token

