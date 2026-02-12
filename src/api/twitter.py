from flask import jsonify
import requests
import logging

TWEET_URL = "https://api.twitter.com/2/tweets"

def post_tweet(access_token, tweet_content):
    """Post a tweet using Twitter API v2"""
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "text": tweet_content
    }
    
    try:
        response = requests.post(TWEET_URL, headers=headers, json=payload)
        
        if response.status_code == 201:
            return jsonify({
                "message": "Tweet posted successfully", 
                "data": response.json().get('data', {})
            }), 201
        elif response.status_code == 401:
            return jsonify({
                "error": "Unauthorized. Token may be expired or invalid",
                "details": response.json()
            }), 401
        elif response.status_code == 403:
            return jsonify({
                "error": "Forbidden. Check your app permissions",
                "details": response.json()
            }), 403
        else:
            logging.error(f"Tweet posting failed: {response.status_code} - {response.text}")
            return jsonify({
                "error": "Failed to post tweet",
                "status_code": response.status_code,
                "details": response.json() if response.text else {}
            }), response.status_code
            
    except requests.exceptions.RequestException as e:
        logging.error(f"Network error while posting tweet: {e}")
        return jsonify({
            "error": "Network error occurred",
            "details": str(e)
        }), 500

def get_user_tweets(access_token, user_id, max_results=10):
    """Get user's tweets from Twitter API"""
    url = f"https://api.twitter.com/2/users/{user_id}/tweets"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    params = {
        "max_results": max_results,
        "tweet.fields": "created_at,public_metrics"
    }
    
    try:
        response = requests.get(url, headers=headers, params=params)
        
        if response.status_code == 200:
            return jsonify({
                "message": "Tweets retrieved successfully",
                "data": response.json()
            }), 200
        else:
            logging.error(f"Failed to retrieve tweets: {response.status_code} - {response.text}")
            return jsonify({
                "error": "Failed to retrieve tweets",
                "details": response.json() if response.text else {}
            }), response.status_code
            
    except requests.exceptions.RequestException as e:
        logging.error(f"Network error while retrieving tweets: {e}")
        return jsonify({
            "error": "Network error occurred",
            "details": str(e)
        }), 500