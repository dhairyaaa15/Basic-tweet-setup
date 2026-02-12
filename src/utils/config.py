import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Configuration settings for the application."""

    # OAuth 2.0
    TWITTER_CLIENT_ID = os.getenv("TWITTER_CLIENT_ID")
    TWITTER_CLIENT_SECRET = os.getenv("TWITTER_CLIENT_SECRET")
    TWITTER_REDIRECT_URI = os.getenv("TWITTER_REDIRECT_URI")
    TWITTER_SCOPES = os.getenv("TWITTER_SCOPES", "tweet.read tweet.write users.read offline.access")

    # MongoDB
    MONGODB_URI = os.getenv("MONGODB_URI")
    DATABASE_NAME = os.getenv("DATABASE_NAME")

    @staticmethod
    def validate():
        missing = []
        if not Config.TWITTER_CLIENT_ID:
            missing.append("TWITTER_CLIENT_ID")
        if not Config.TWITTER_CLIENT_SECRET:
            missing.append("TWITTER_CLIENT_SECRET")
        if not Config.TWITTER_REDIRECT_URI:
            missing.append("TWITTER_REDIRECT_URI")
        if not Config.MONGODB_URI:
            missing.append("MONGODB_URI")
        if not Config.DATABASE_NAME:
            missing.append("DATABASE_NAME")
        if missing:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")