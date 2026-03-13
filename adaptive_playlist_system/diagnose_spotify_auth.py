"""
Spotify Authentication Diagnostic Tool
This script helps diagnose why you're getting 403 errors from Spotify API
"""

import os
import json
import time
from datetime import datetime
from dotenv import load_dotenv
import spotipy
from spotipy.oauth2 import SpotifyOAuth

load_dotenv()

print("="*70)
print("SPOTIFY AUTHENTICATION DIAGNOSTICS")
print("="*70)

# Check environment variables
print("\n1. ENVIRONMENT VARIABLES CHECK:")
client_id = os.getenv("SPOTIFY_CLIENT_ID")
client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI")

if client_id:
    print(f"   ✓ SPOTIFY_CLIENT_ID: {client_id[:8]}...{client_id[-4:]}")
else:
    print("   ❌ SPOTIFY_CLIENT_ID: NOT FOUND")

if client_secret:
    print(f"   ✓ SPOTIFY_CLIENT_SECRET: {client_secret[:8]}...{client_secret[-4:]}")
else:
    print("   ❌ SPOTIFY_CLIENT_SECRET: NOT FOUND")

if redirect_uri:
    print(f"   ✓ SPOTIFY_REDIRECT_URI: {redirect_uri}")
else:
    print("   ❌ SPOTIFY_REDIRECT_URI: NOT FOUND")

# Check cache file
print("\n2. CACHE FILE CHECK:")
cache_path = ".spotify_cache"
if os.path.exists(cache_path):
    print(f"   ⚠ Cache file exists: {cache_path}")
    try:
        with open(cache_path, 'r') as f:
            cache_data = json.load(f)
            print(f"   Token expires at: {datetime.fromtimestamp(cache_data.get('expires_at', 0))}")
            print(f"   Current time: {datetime.now()}")
            if time.time() > cache_data.get('expires_at', 0):
                print("   ❌ Token is EXPIRED")
            else:
                print("   ✓ Token is still valid")
            
            print(f"   Scopes: {cache_data.get('scope', 'N/A')}")
    except Exception as e:
        print(f"   ❌ Error reading cache: {e}")
    
    # Delete old cache
    user_input = input("\n   Delete cache and get fresh token? (y/n): ")
    if user_input.lower() == 'y':
        os.remove(cache_path)
        print("   ✓ Cache deleted")
else:
    print(f"   ✓ No cache file found (will create fresh one)")

# Test authentication
print("\n3. AUTHENTICATION TEST:")
print("   Opening browser for authentication...")

SCOPES = " ".join([
    "user-read-recently-played",
    "user-top-read", 
    "user-library-read",
    "user-read-playback-state",
    "user-read-currently-playing"
])

try:
    auth_manager = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SCOPES,
        cache_path=cache_path,
        show_dialog=True,
        requests_timeout=10
    )
    
    token_info = auth_manager.get_access_token(as_dict=True, check_cache=False)
    sp = spotipy.Spotify(auth=token_info['access_token'])
    
    print(f"   ✓ Token obtained")
    print(f"   Expires at: {datetime.fromtimestamp(token_info['expires_at'])}")
    print(f"   Access token: {token_info['access_token'][:20]}...")
    
except Exception as e:
    print(f"   ❌ Authentication failed: {e}")
    print("\n   TROUBLESHOOTING:")
    print("   1. Check your Spotify Developer Dashboard:")
    print("      https://developer.spotify.com/dashboard")
    print("   2. Verify your app settings:")
    print(f"      - Redirect URI must EXACTLY match: {redirect_uri}")
    print("      - App must be in 'Development Mode' (can have max 25 users)")
    print("   3. Make sure your .env file has correct credentials")
    exit(1)

# Test user endpoints
print("\n4. USER ENDPOINT TEST:")
try:
    user = sp.current_user()
    print(f"   ✓ current_user(): {user['id']}")
except Exception as e:
    print(f"   ❌ current_user() failed: {e}")

try:
    recent = sp.current_user_recently_played(limit=1)
    print(f"   ✓ recently_played(): {len(recent['items'])} tracks")
except Exception as e:
    print(f"   ❌ recently_played() failed: {e}")

# Test public endpoints (these are causing 403)
print("\n5. PUBLIC ENDPOINT TEST (CRITICAL):")
try:
    # Get a track ID from recent plays if possible
    test_track_id = "11dFghVXANMlKmJXsNCbNl"  # Random track
    
    try:
        recent = sp.current_user_recently_played(limit=1)
        if recent['items']:
            test_track_id = recent['items'][0]['track']['id']
            print(f"   Using your recent track: {test_track_id}")
    except:
        print(f"   Using test track: {test_track_id}")
    
    # Test audio features
    try:
        features = sp.audio_features([test_track_id])
        if features and features[0]:
            print(f"   ✓ audio_features(): SUCCESS")
            print(f"      Energy: {features[0].get('energy')}, Valence: {features[0].get('valence')}")
        else:
            print(f"   ❌ audio_features(): Returned None")
    except Exception as e:
        print(f"   ❌ audio_features(): FAILED - {e}")
        print("\n   THIS IS THE PROBLEM!")
        print("   Possible causes:")
        print("   1. Token doesn't have permission for public endpoints")
        print("   2. Spotify app configuration issue")
        print("   3. Network/firewall blocking requests")
        
    # Test artists endpoint
    test_artist_id = "0OdUWJ0sBjDrqHygGUXeCF"  # Random artist
    try:
        artist_data = sp.artists([test_artist_id])
        if artist_data and 'artists' in artist_data:
            print(f"   ✓ artists(): SUCCESS")
            print(f"      Artist: {artist_data['artists'][0].get('name')}")
        else:
            print(f"   ❌ artists(): Returned None")
    except Exception as e:
        print(f"   ❌ artists(): FAILED - {e}")

except Exception as e:
    print(f"   ❌ Test setup failed: {e}")

print("\n6. RECOMMENDATIONS:")
if not os.path.exists(cache_path):
    print("   ✓ You should now have a fresh token")
    print("   → Run: python phase1_data_collection.py")
else:
    print("   → The diagnostic should have helped identify the issue")
    print("   → Check the error messages above")

print("\n" + "="*70)
print("If audio_features() and artists() still fail with 403:")
print("1. Go to https://developer.spotify.com/dashboard")
print("2. Click on your app")
print("3. Click 'Settings'")
print(f"4. Verify Redirect URI is EXACTLY: {redirect_uri}")
print("5. Click 'Users and Access' - add your Spotify account email")
print("6. Try creating a completely NEW Spotify app if nothing works")
print("="*70)
