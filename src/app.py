from flask import Flask, redirect, url_for, session, request, jsonify
from flask_cors import CORS
from auth.oauth2 import get_authorization_url, exchange_code_for_token, get_user_info
from models.user import User
from auth.oauth2 import post_tweet_oauth2, upload_media
from models.tweet import Tweet
from utils.config import Config
from utils.database import db_instance
import os
from dotenv import load_dotenv
import logging
from urllib.parse import urlencode

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'your_fallback_secret_key')

# Session configuration
app.config['SESSION_COOKIE_SAMESITE'] = 'None'
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = 1800  # 30 minutes

# Configure CORS
CORS(app, supports_credentials=True, origins=['http://localhost:5173', 'http://127.0.0.1:5173','https://twitter-oauth2-0.vercel.app'])

# Frontend URL configuration
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:5173')

# Initialize database indexes on startup
try:
    db_instance.create_indexes()
except Exception as e:
    logging.error(f"Failed to create database indexes: {e}")

@app.route('/')
def home():
    twitter_user_id = session.get('twitter_user_id')
    logging.info(f"Home route accessed. Twitter user ID in session: {twitter_user_id}")
    
    if twitter_user_id:
        try:
            user_model = User()
            user = user_model.get_user_by_twitter_id(twitter_user_id)
            user_model.close_connection()
            
            if user:
                user_data = {
                    "id": user.get("twitter_id"),
                    "username": user.get("username") or user.get("screen_name"),
                    "name": user.get("name"),
                    "profile_image_url": user.get("profile_image_url"),
                    "verified": user.get("verified", False)
                }
                logging.info(f"User authenticated: {user_data['username']}")
                return jsonify({
                    "message": "Welcome to the Twitter OAuth Backend!",
                    "user": user_data,
                    "authenticated": True
                })
        except Exception as e:
            logging.error(f"Error getting user from database: {e}")
    
    logging.info("User not authenticated")
    return jsonify({
        "message": "Welcome to the Twitter OAuth Backend!",
        "authenticated": False,
        "login_url": "/login"
    })

@app.route('/login')
def login():
    """Initiate Twitter OAuth 2.0 flow"""
    # Clear any existing session
    session.clear()
    url = get_authorization_url()
    logging.info(f"Redirecting to OAuth URL: {url}")
    return redirect(url)

@app.route('/auth/callback')
def callback():
    error = request.args.get('error')
    if error:
        logging.error(f"OAuth error: {error}")
        error_params = urlencode({'error': error, 'auth': 'failed'})
        return redirect(f"{FRONTEND_URL}?{error_params}")

    code = request.args.get('code')
    state = request.args.get('state')
    
    stored_state = session.get('oauth_state')
    stored_verifier = session.get('code_verifier')
    
    logging.info(f"Callback received - Code: {code[:10] if code else None}..., State: {state}")
    logging.info(f"Stored state: {stored_state}, Has verifier: {bool(stored_verifier)}")
    
    if not code or not state:
        logging.error("Missing code or state parameter")
        error_params = urlencode({'error': 'missing_parameters', 'auth': 'failed'})
        return redirect(f"{FRONTEND_URL}?{error_params}")
    
    if state != stored_state:
        logging.error(f"State mismatch - received: {state}, stored: {stored_state}")
        error_params = urlencode({'error': 'invalid_state', 'auth': 'failed'})
        return redirect(f"{FRONTEND_URL}?{error_params}")
    
    if not stored_verifier:
        logging.error("No code verifier found in session")
        error_params = urlencode({'error': 'missing_verifier', 'auth': 'failed'})
        return redirect(f"{FRONTEND_URL}?{error_params}")

    try:
        # Exchange code for token
        token_data = exchange_code_for_token(code)
        access_token = token_data['access_token']
        refresh_token = token_data.get('refresh_token')
        
        # Get user info
        user_data = get_user_info(access_token)
        twitter_user_id = user_data['id']

        # Save/update user in DB
        user_model = User()
        try:
            user_model.create_user(user_data)
            user_model.update_user_tokens(twitter_user_id, access_token, refresh_token)
        except Exception as db_error:
            logging.error(f"Database error: {db_error}")
        finally:
            user_model.close_connection()

        # Store in session
        session['twitter_user_id'] = twitter_user_id
        session['access_token'] = access_token
        if refresh_token:
            session['refresh_token'] = refresh_token
        
        # Clear OAuth session data
        session.pop('code_verifier', None)
        session.pop('oauth_state', None)

        params = urlencode({'auth': 'success', 'user': user_data['username']})
        return redirect(f"{FRONTEND_URL}?{params}")

    except Exception as e:
        logging.error(f"OAuth callback error: {e}")
        error_params = urlencode({'error': 'authentication_failed', 'auth': 'failed', 'details': str(e)})
        return redirect(f"{FRONTEND_URL}?{error_params}")

@app.route('/api/auth/exchange_code', methods=['POST'])
def exchange_code_route():
    """Exchange auth code for access token, called by frontend."""
    data = request.get_json()
    code = data.get('code')
    state = data.get('state')
    
    stored_state = session.get('oauth_state')
    stored_verifier = session.get('code_verifier')
    
    logging.info(f"Code exchange - State: {state}")
    logging.info(f"Stored state: {stored_state}, Has verifier: {bool(stored_verifier)}")

    if not code or not state:
        logging.warning("Missing code or state parameter")
        return jsonify({"error": "Missing code or state parameter"}), 400
    
    if state != stored_state:
        logging.warning(f"State mismatch - received: {state}, stored: {stored_state}")
        return jsonify({"error": "Invalid state parameter"}), 400
    
    if not stored_verifier:
        logging.warning("No code verifier found in session")
        return jsonify({"error": "No code verifier found in session"}), 400

    try:
        # Exchange code for token
        token_data = exchange_code_for_token(code)
        access_token = token_data['access_token']
        refresh_token = token_data.get('refresh_token')
        
        # Get user info
        user_data = get_user_info(access_token)
        twitter_user_id = user_data['id']

        # Save/update user in DB
        user_model = User()
        try:
            user_model.create_user(user_data)
            user_model.update_user_tokens(twitter_user_id, access_token, refresh_token)
        except Exception as db_error:
            logging.error(f"Database error: {db_error}")
            # Continue even if DB fails
        finally:
            user_model.close_connection()

        # Store in session
        session['twitter_user_id'] = twitter_user_id
        session['access_token'] = access_token
        if refresh_token:
            session['refresh_token'] = refresh_token
        
        # Clear OAuth session data
        session.pop('code_verifier', None)
        session.pop('oauth_state', None)
        
        logging.info(f"Successfully authenticated user {user_data['username']}")

        return jsonify({"message": "Authentication successful", "user": user_data})
    except Exception as e:
        logging.error(f"Code exchange error: {e}")
        return jsonify({"error": "Authentication failed", "details": str(e)}), 500

@app.route('/upload_media', methods=['POST'])
def upload_media_route():
    access_token = session.get('access_token')
    if not session.get('twitter_user_id') or not access_token:
        return jsonify({"error": "Not authenticated"}), 401

    file = request.files.get('media')
    if not file:
        return jsonify({"error": "No media file provided"}), 400

    allowed = {'image/jpeg', 'image/png', 'image/gif', 'image/webp'}
    if file.content_type not in allowed:
        return jsonify({"error": "Unsupported image type. Use JPEG, PNG, GIF, or WebP"}), 400

    media_id, error = upload_media(access_token, file.read(), file.content_type)
    if error:
        return jsonify({"error": error}), 400

    return jsonify({"media_id": media_id}), 200

@app.route('/post_tweet', methods=['POST'])
def post_tweet_route():
    twitter_user_id = session.get('twitter_user_id')
    access_token = session.get('access_token')
    if not twitter_user_id or not access_token:
        return jsonify({"error": "Not authenticated. Please login first."}), 401
    # Get tweet content from request
    data = request.get_json()
    if not data or 'text' not in data:
        return jsonify({"error": "Tweet text is required"}), 400

    tweet_content = data['text']
    media_ids = data.get('media_ids')

    if len(tweet_content) > 280:
        return jsonify({"error": "Tweet text exceeds 280 characters"}), 400

    # Post tweet using OAuth 2.0
    tweet_response, error = post_tweet_oauth2(access_token, tweet_content, media_ids)

    if error:
        return jsonify({"error": error}), 400

    if tweet_response:
        try:
            # Save tweet to database
            tweet_data = tweet_response.get('data', {})
            tweet_model = Tweet()
            tweet_model.save_tweet(twitter_user_id, tweet_data, tweet_content)
            tweet_model.close_connection()

            return jsonify({
                "message": "Tweet posted successfully",
                "data": tweet_data
            }), 201

        except Exception as e:
            logging.error(f"Failed to save tweet to database: {e}")
            return jsonify({
                "message": "Tweet posted successfully but failed to save to database",
                "data": tweet_response.get('data', {})
            }), 201

    return jsonify({"error": "Failed to post tweet"}), 400

@app.route('/user')
def user_profile():
    """Get current user profile"""
    twitter_user_id = session.get('twitter_user_id')
    if not twitter_user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    user_model = User()
    user = user_model.get_user_by_twitter_id(twitter_user_id)
    user_model.close_connection()
    
    if user:
        user_data = {
            "id": user.get("twitter_id"),
            "username": user.get("username") or user.get("screen_name"),
            "name": user.get("name"),
            "profile_image_url": user.get("profile_image_url"),
            "verified": user.get("verified", False),
            "created_at": user.get("created_at"),
            "last_login": user.get("last_login")
        }
        return jsonify({"user": user_data})
    
    return jsonify({"error": "User not found"}), 404

@app.route('/user/tweets')
def user_tweets():
    """Get user's tweets from database"""
    twitter_user_id = session.get('twitter_user_id')
    if not twitter_user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    limit = request.args.get('limit', 10, type=int)
    
    tweet_model = Tweet()
    tweets = tweet_model.get_user_tweets(twitter_user_id, limit)
    tweet_model.close_connection()
    
    # Convert ObjectId to string for JSON serialization
    for tweet in tweets:
        tweet['_id'] = str(tweet['_id'])
    
    return jsonify({"tweets": tweets})

@app.route('/logout')
def logout():
    """Logout user"""
    twitter_user_id = session.get('twitter_user_id')
    
    if twitter_user_id:
        # Remove tokens from database
        user_model = User()
        user_model.delete_user_tokens(twitter_user_id)
        user_model.close_connection()
    
    session.clear()
    return jsonify({"message": "Logged out successfully"})

@app.route('/debug/session')
def debug_session():
    """Debug route to check session contents"""
    return jsonify({
        "session_data": {
            "twitter_user_id": session.get('twitter_user_id'),
            "has_access_token": bool(session.get('access_token')),
            "has_code_verifier": bool(session.get('code_verifier')),
            "has_oauth_state": bool(session.get('oauth_state')),
            "oauth_state": session.get('oauth_state'),
            "session_keys": list(session.keys())
        }
    })

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

if __name__ == '__main__':
    # Validate configuration
    try:
        Config.validate()
    except ValueError as e:
        logging.error(f"Configuration error: {e}")
        exit(1)
    
    port = int(os.getenv('PORT', 5000))
    host = os.getenv('HOST', '127.0.0.1')
    debug = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'
    
    app.run(host=host, port=port, debug=debug)