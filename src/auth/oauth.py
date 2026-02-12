from flask import redirect, request, session, url_for
from requests_oauthlib import OAuth1Session
import os
import secrets
import logging

# OAuth 1.0a endpoints
REQUEST_TOKEN_URL = "https://api.twitter.com/oauth/request_token"
AUTHORIZATION_URL = "https://api.twitter.com/oauth/authorize"
ACCESS_TOKEN_URL = "https://api.twitter.com/oauth/access_token"
VERIFY_CREDENTIALS_URL = "https://api.twitter.com/1.1/account/verify_credentials.json"

# Twitter API credentials
API_KEY = os.getenv("TWITTER_API_KEY")
API_SECRET = os.getenv("TWITTER_API_SECRET")
CALLBACK_URL = os.getenv("TWITTER_CALLBACK_URL")

def generate_authorization_url():
    """Generate Twitter OAuth 1.0a authorization URL"""
    try:
        # Create OAuth1Session
        oauth = OAuth1Session(
            API_KEY,
            client_secret=API_SECRET,
            callback_uri=CALLBACK_URL
        )
        
        # Get request token
        response = oauth.fetch_request_token(REQUEST_TOKEN_URL)
        
        # Store request token in session
        session['oauth_token'] = response['oauth_token']
        session['oauth_token_secret'] = response['oauth_token_secret']
        
        # Generate authorization URL
        authorization_url = oauth.authorization_url(AUTHORIZATION_URL)
        
        logging.info(f"Generated authorization URL: {authorization_url}")
        return authorization_url
        
    except Exception as e:
        logging.error(f"Error generating authorization URL: {e}")
        raise

def handle_oauth_callback():
    """Handle OAuth 1.0a callback and exchange for access token"""
    try:
        # Get verifier from callback
        oauth_verifier = request.args.get('oauth_verifier')
        oauth_token = request.args.get('oauth_token')
        
        if not oauth_verifier or not oauth_token:
            return None, "Missing OAuth verifier or token"
        
        # Verify the token matches what we stored
        stored_token = session.get('oauth_token')
        if oauth_token != stored_token:
            return None, "OAuth token mismatch"
        
        # Get stored token secret
        oauth_token_secret = session.get('oauth_token_secret')
        if not oauth_token_secret:
            return None, "Missing OAuth token secret"
        
        # Create OAuth1Session with verifier
        oauth = OAuth1Session(
            API_KEY,
            client_secret=API_SECRET,
            resource_owner_key=oauth_token,
            resource_owner_secret=oauth_token_secret,
            verifier=oauth_verifier
        )
        
        # Exchange for access token
        access_token_response = oauth.fetch_access_token(ACCESS_TOKEN_URL)
        
        return access_token_response, None
        
    except Exception as e:
        logging.error(f"Error in OAuth callback: {e}")
        return None, str(e)

def get_user_info(access_token, access_token_secret):
    """Get user information using access token"""
    try:
        # Create OAuth1Session with access token
        oauth = OAuth1Session(
            API_KEY,
            client_secret=API_SECRET,
            resource_owner_key=access_token,
            resource_owner_secret=access_token_secret
        )
        
        # Get user info
        response = oauth.get(VERIFY_CREDENTIALS_URL)
        
        if response.status_code == 200:
            return response.json()
        else:
            logging.error(f"Failed to get user info: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        logging.error(f"Error getting user info: {e}")
        return None

def post_tweet_oauth1(access_token, access_token_secret, tweet_text):
    """Post a tweet using OAuth 1.0a"""
    try:
        # Create OAuth1Session with access token
        oauth = OAuth1Session(
            API_KEY,
            client_secret=API_SECRET,
            resource_owner_key=access_token,
            resource_owner_secret=access_token_secret
        )
        
        # Post tweet using Twitter API v2
        tweet_url = "https://api.twitter.com/2/tweets"
        payload = {"text": tweet_text}
        
        response = oauth.post(tweet_url, json=payload)
        
        if response.status_code == 201:
            return response.json(), None
        else:
            error_msg = f"Failed to post tweet: {response.status_code} - {response.text}"
            logging.error(error_msg)
            return None, error_msg
            
    except Exception as e:
        error_msg = f"Error posting tweet: {e}"
        logging.error(error_msg)
        return None, error_msg