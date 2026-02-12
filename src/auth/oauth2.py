import os
import base64
import hashlib
import secrets
import requests
import logging
from flask import session, request
from utils.config import Config

AUTH_URL = "https://twitter.com/i/oauth2/authorize"
TOKEN_URL = "https://api.twitter.com/2/oauth2/token"
USERINFO_URL = "https://api.twitter.com/2/users/me"

def generate_pkce_pair():
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode('utf-8')
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode('utf-8')).digest()
    ).rstrip(b'=').decode('utf-8')
    return code_verifier, code_challenge

def get_authorization_url():
    # Clear any existing session data first
    session.pop('code_verifier', None)
    session.pop('oauth_state', None)
    
    code_verifier, code_challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(32)  # Make state longer
    
    session['code_verifier'] = code_verifier
    session['oauth_state'] = state
    
    logging.info(f"Generated new OAuth state: {state}")

    params = {
        "response_type": "code",
        "client_id": Config.TWITTER_CLIENT_ID,
        "redirect_uri": Config.TWITTER_REDIRECT_URI,
        "scope": Config.TWITTER_SCOPES,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256"
    }
    url = AUTH_URL + "?" + "&".join(f"{k}={requests.utils.quote(str(v))}" for k, v in params.items())
    return url

def exchange_code_for_token(code):
    code_verifier = session.get('code_verifier')
    if not code_verifier:
        raise ValueError("Code verifier not found in session")
    
    logging.info(f"Exchanging code for token with verifier: {code_verifier[:10]}...")
    
    # Prepare Basic Auth header
    auth_header = base64.b64encode(
        f"{Config.TWITTER_CLIENT_ID}:{Config.TWITTER_CLIENT_SECRET}".encode()
    ).decode()
    
    data = {
        "grant_type": "authorization_code",
        "client_id": Config.TWITTER_CLIENT_ID,
        "redirect_uri": Config.TWITTER_REDIRECT_URI,
        "code": code,
        "code_verifier": code_verifier,
    }
    
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Authorization": f"Basic {auth_header}"
    }
    
    logging.info(f"Token exchange request data: {dict(data)}")
    logging.info(f"Redirect URI: {Config.TWITTER_REDIRECT_URI}")
    
    resp = requests.post(TOKEN_URL, data=data, headers=headers)
    
    if resp.status_code != 200:
        logging.error(f"Token exchange failed: {resp.status_code}")
        logging.error(f"Response: {resp.text}")
        resp.raise_for_status()
    
    return resp.json()

def get_user_info(access_token):
    headers = {"Authorization": f"Bearer {access_token}"}
    resp = requests.get(USERINFO_URL, headers=headers, params={"user.fields": "id,name,username,profile_image_url,verified"})
    resp.raise_for_status()
    return resp.json().get("data")

def post_tweet_oauth2(access_token, tweet_text):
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