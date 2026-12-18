import os
from dotenv import load_dotenv

# 載入 .env 檔案中的環境變數
load_dotenv()

class Settings:
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    SESSION_SECRET_KEY: str = os.getenv("SESSION_SECRET_KEY", "")
    
    ACCESS_TOKEN_EXPIRE_SECONDS: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_SECONDS", "28800"))
    AUTH_SUCCESS_REDIRECT_URL: str = os.getenv("AUTH_SUCCESS_REDIRECT_URL", "/")
    S3_ENDPOINT_URL: str = os.getenv("S3_ENDPOINT_URL", "http://127.0.0.1:9000")
    S3_PUBLIC_ENDPOINT_URL: str | None = os.getenv("S3_PUBLIC_ENDPOINT_URL", None)
    S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY", "")
    S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY", "")
    S3_BUCKET_NAME: str = os.getenv("S3_BUCKET_NAME", "form-3d-assets")
    S3_REGION: str = os.getenv("S3_REGION", "us-east-1")

settings = Settings()