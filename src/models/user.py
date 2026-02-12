from pymongo import MongoClient
from datetime import datetime
import os
from utils.config import Config
import requests

class User:
    def __init__(self):
        self.client = MongoClient(Config.MONGODB_URI)
        self.db = self.client[Config.DATABASE_NAME]
        self.collection = self.db.users
    
    def create_user_oauth1(self, user_data):
        """Create or update user in database (OAuth 1.0a format)"""
        user_doc = {
            "twitter_id": str(user_data.get("id")),
            "username": user_data.get("screen_name") or user_data.get("username"),
            "name": user_data.get("name"),
            "profile_image_url": user_data.get("profile_image_url_https") or user_data.get("profile_image_url"),
            "verified": user_data.get("verified", False),
            "followers_count": user_data.get("followers_count", 0),
            "following_count": user_data.get("friends_count", 0),
            "updated_at": datetime.utcnow()
        }
        
        # Upsert user (update if exists, create if not)
        result = self.collection.update_one(
            {"twitter_id": str(user_data.get("id"))},
            {
                "$set": user_doc,
                "$setOnInsert": {"created_at": datetime.utcnow()}
            },
            upsert=True
        )
        
        return result
    
    def create_user(self, user_data):
        """Create or update user in database (OAuth 2.0 format)"""
        user_doc = {
            "twitter_id": str(user_data.get("id")),
            "username": user_data.get("username"),
            "name": user_data.get("name"),
            "profile_image_url": user_data.get("profile_image_url"),
            "verified": user_data.get("verified", False),
            "updated_at": datetime.utcnow()
        }
        
        # Upsert user (update if exists, create if not)
        result = self.collection.update_one(
            {"twitter_id": str(user_data.get("id"))},
            {
                "$set": user_doc,
                "$setOnInsert": {"created_at": datetime.utcnow()}
            },
            upsert=True
        )
        
        return result
    
    def get_user_by_twitter_id(self, twitter_id):
        """Get user by Twitter ID"""
        return self.collection.find_one({"twitter_id": str(twitter_id)})
    
    def update_user_tokens(self, twitter_id, access_token, refresh_token=None):
        """Update user tokens"""
        update_data = {
            "access_token": access_token,
            "updated_at": datetime.utcnow(),
            "last_login": datetime.utcnow()
        }
        
        if refresh_token:
            update_data["refresh_token"] = refresh_token
        
        result = self.collection.update_one(
            {"twitter_id": str(twitter_id)},
            {"$set": update_data}
        )
        
        return result
    
    def get_user_tokens(self, twitter_id):
        """Get user tokens"""
        user = self.collection.find_one(
            {"twitter_id": str(twitter_id)},
            {"access_token": 1, "access_token_secret": 1}
        )
        return user
    
    def delete_user_tokens(self, twitter_id):
        """Delete user tokens (logout)"""
        result = self.collection.update_one(
            {"twitter_id": str(twitter_id)},
            {"$unset": {"access_token": "", "access_token_secret": ""}}
        )
        return result
    
    def close_connection(self):
        """Close database connection"""
        self.client.close()
    
    def post_tweet_oauth2(self, access_token, tweet_text):
        url = "https://api.twitter.com/2/tweets"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        payload = {"text": tweet_text}
        resp = requests.post(url, headers=headers, json=payload)
        if resp.status_code == 201:
            return resp.json(), None
        else:
            return None, resp.text