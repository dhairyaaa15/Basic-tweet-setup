from pymongo import MongoClient
from datetime import datetime
from utils.config import Config

class Tweet:
    def __init__(self):
        self.client = MongoClient(Config.MONGODB_URI)
        self.db = self.client[Config.DATABASE_NAME]
        self.collection = self.db.tweets
    
    def save_tweet(self, twitter_id, tweet_data, tweet_content):
        """Save tweet information to database"""
        tweet_doc = {
            "twitter_user_id": twitter_id,
            "tweet_id": tweet_data.get("id"),
            "text": tweet_content,
            "created_at": datetime.utcnow(),
            "twitter_created_at": tweet_data.get("created_at"),
            "public_metrics": tweet_data.get("public_metrics", {}),
            "edit_history_tweet_ids": tweet_data.get("edit_history_tweet_ids", []),
            "status": "posted"
        }
        
        result = self.collection.insert_one(tweet_doc)
        return result
    
    def get_user_tweets(self, twitter_id, limit=10):
        """Get user's tweets from database"""
        tweets = self.collection.find(
            {"twitter_user_id": twitter_id}
        ).sort("created_at", -1).limit(limit)
        
        return list(tweets)
    
    def get_tweet_by_id(self, tweet_id):
        """Get tweet by Twitter ID"""
        return self.collection.find_one({"tweet_id": tweet_id})
    
    def update_tweet_metrics(self, tweet_id, metrics):
        """Update tweet metrics"""
        result = self.collection.update_one(
            {"tweet_id": tweet_id},
            {"$set": {"public_metrics": metrics, "updated_at": datetime.utcnow()}}
        )
        return result
    
    def close_connection(self):
        """Close database connection"""
        self.client.close()