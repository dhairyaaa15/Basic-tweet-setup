from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
import logging
from utils.config import Config

class Database:
    _instance = None
    _client = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Database, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._client is None:
            self.connect()
    
    def connect(self):
        """Connect to MongoDB"""
        try:
            self._client = MongoClient(
                Config.MONGODB_URI,
                serverSelectionTimeoutMS=5000  # 5 second timeout
            )
            # Test the connection
            self._client.admin.command('ping')
            logging.info("Successfully connected to MongoDB")
        except ConnectionFailure as e:
            logging.error(f"Failed to connect to MongoDB: {e}")
            raise
        except ServerSelectionTimeoutError as e:
            logging.error(f"MongoDB server selection timeout: {e}")
            raise
    
    def get_client(self):
        """Get MongoDB client"""
        return self._client
    
    def get_database(self):
        """Get database instance"""
        return self._client[Config.DATABASE_NAME]
    
    def close_connection(self):
        """Close MongoDB connection"""
        if self._client:
            self._client.close()
            logging.info("MongoDB connection closed")
    
    def create_indexes(self):
        """Create database indexes for better performance"""
        db = self.get_database()
        
        # Create indexes for users collection
        users_collection = db.users
        users_collection.create_index("twitter_id", unique=True)
        users_collection.create_index("username")
        
        # Create indexes for tweets collection
        tweets_collection = db.tweets
        tweets_collection.create_index("twitter_user_id")
        tweets_collection.create_index("tweet_id", unique=True)
        tweets_collection.create_index("created_at")
        
        logging.info("Database indexes created successfully")

# Initialize database connection
db_instance = Database()