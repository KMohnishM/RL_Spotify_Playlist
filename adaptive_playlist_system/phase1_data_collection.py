import os
import json
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import time

load_dotenv()

# Extended scopes for comprehensive data collection
# Note: Audio features and artist details are public endpoints but need valid auth
SCOPES = " ".join([
    "user-read-recently-played",
    "user-top-read", 
    "user-library-read",
    "user-read-playback-state",  # For future playback monitoring
    "user-read-currently-playing"
])

# Check if cache exists and warn user
cache_path = ".spotify_cache"
if os.path.exists(cache_path):
    # Try to load and check token age
    try:
        with open(cache_path, 'r') as f:
            cache_data = json.load(f)
            if 'expires_at' in cache_data:
                expires_at = cache_data['expires_at']
                current_time = int(time.time())
                if current_time > expires_at:
                    print("⚠ Cached token is expired. Deleting cache...")
                    os.remove(cache_path)
                else:
                    age_hours = (current_time - (expires_at - 3600)) / 3600
                    if age_hours > 0.5:  # If token is older than 30 minutes
                        print(f"⚠ Token is {age_hours:.1f} hours old. May cause issues.")
                        print("  If you see 403 errors, run: rm .spotify_cache")
    except:
        pass

# Create auth manager - will force re-authentication if cache was deleted
auth_manager = SpotifyOAuth(
    client_id=os.getenv("SPOTIFY_CLIENT_ID"),
    client_secret=os.getenv("SPOTIFY_CLIENT_SECRET"),
    redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI"),
    scope=SCOPES,
    cache_path=cache_path,
    show_dialog=True,  # Force re-login dialog to get fresh token
    requests_timeout=10
)

# Get fresh token and create client with auth_manager (not raw token)
# This ensures automatic token refresh
token_info = auth_manager.get_access_token(as_dict=True, check_cache=True)
sp = spotipy.Spotify(auth_manager=auth_manager)

print("Collecting comprehensive user data...")
print("Note: Spotify API allows audio features for up to 100 tracks per request.")

# Validate token by testing a simple call
try:
    user = sp.current_user()
    print(f"✓ Authenticated as: {user['id']}")
    print(f"✓ Token valid until: {datetime.fromtimestamp(token_info['expires_at']).strftime('%Y-%m-%d %H:%M:%S')}")
except Exception as e:
    print(f"❌ Authentication failed: {e}")
    print("→ Delete .spotify_cache and re-run: rm .spotify_cache; python phase1_data_collection.py")
    exit(1)

recent = sp.current_user_recently_played(limit=50)
top_tracks = sp.current_user_top_tracks(limit=50, time_range='medium_term')

interactions = []
songs = {}
artists = {}

# Process recently played tracks
for item in recent["items"]:
    track = item["track"]
    if not track or not track.get("id"):
        continue
    
    track_id = track.get("id")
    interactions.append({
        "interaction_id": str(uuid.uuid4()),
        "song_id": track_id,
        "timestamp": item.get("played_at"),
        "skipped": False,  # Will be detected in phase2
        "liked": None,
        "disliked": None
    })
    
    # Store basic track info
    songs[track_id] = {
        "song_id": track_id,
        "name": track.get("name"),
        "duration_ms": track.get("duration_ms", 0),
        "popularity": track.get("popularity", 0),
        "artist_ids": [a.get("id") for a in track.get("artists", []) if a.get("id")],
        "artist_names": [a.get("name") for a in track.get("artists", [])],
        "album_id": track.get("album", {}).get("id"),
        "explicit": track.get("explicit", False),
        "release_date": track.get("album", {}).get("release_date")
    }
    
    # Store artist info
    for artist in track.get("artists", []):
        if artist.get("id") and artist.get("id") not in artists:
            artists[artist.get("id")] = {
                "artist_id": artist.get("id"),
                "name": artist.get("name")
            }

# Process top tracks (positive signal)
print("Collecting top tracks...")
for track in top_tracks.get("items", []):
    if not track or not track.get("id"):
        continue
    
    track_id = track.get("id")
    if track_id not in songs:
        songs[track_id] = {
            "song_id": track_id,
            "name": track.get("name"),
            "duration_ms": track.get("duration_ms", 0),
            "popularity": track.get("popularity", 0),
            "artist_ids": [a.get("id") for a in track.get("artists", []) if a.get("id")],
            "artist_names": [a.get("name") for a in track.get("artists", [])],
            "album_id": track.get("album", {}).get("id"),
            "explicit": track.get("explicit", False),
            "release_date": track.get("album", {}).get("release_date")
        }
    
    # Add as implicit positive interaction
    interactions.append({
        "interaction_id": str(uuid.uuid4()),
        "song_id": track_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "skipped": False,
        "liked": True,  # Top tracks are implicit likes
        "disliked": False
    })
    
    for artist in track.get("artists", []):
        if artist.get("id") and artist.get("id") not in artists:
            artists[artist.get("id")] = {
                "artist_id": artist.get("id"),
                "name": artist.get("name")
            }

# Fetch audio features (Spotify allows up to 100 tracks per request)
print("Fetching audio features...")
track_ids = list(songs.keys())
audio_features_map = {}

# Helper function for retrying with fresh token and client recreation
def fetch_with_retry(fetch_func, max_retries=2):
    """Retry API call with complete client recreation on 403 errors."""
    global sp, auth_manager, token_info
    
    for attempt in range(max_retries):
        try:
            return fetch_func()
        except Exception as e:
            error_str = str(e)
            if "403" in error_str and attempt < max_retries - 1:
                print(f"  → Attempt {attempt + 1} failed with 403. Recreating client...")
                try:
                    # Delete cache and force complete re-authentication
                    if os.path.exists(cache_path):
                        os.remove(cache_path)
                        print("  → Deleted stale cache")
                    
                    # Recreate auth manager and get completely fresh token
                    auth_manager = SpotifyOAuth(
                        client_id=os.getenv("SPOTIFY_CLIENT_ID"),
                        client_secret=os.getenv("SPOTIFY_CLIENT_SECRET"),
                        redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI"),
                        scope=SCOPES,
                        cache_path=cache_path,
                        show_dialog=True,
                        requests_timeout=10
                    )
                    token_info = auth_manager.get_access_token(as_dict=True, check_cache=False)
                    sp = spotipy.Spotify(auth_manager=auth_manager)
                    print(f"  → New token obtained, expires at {datetime.fromtimestamp(token_info['expires_at']).strftime('%H:%M:%S')}")
                    time.sleep(1)
                except Exception as refresh_error:
                    print(f"  → Token refresh failed: {refresh_error}")
                    raise e
            else:
                raise e
    return None

for i in range(0, len(track_ids), 100):
    batch = track_ids[i:i+100]
    try:
        # Use retry wrapper
        def fetch_audio():
            return sp.audio_features(batch)
        
        features = fetch_with_retry(fetch_audio)
        
        if features:
            for feat in features:
                if feat and feat.get("id"):
                    audio_features_map[feat["id"]] = {
                        "danceability": feat.get("danceability", 0.5),
                        "energy": feat.get("energy", 0.5),
                        "key": feat.get("key", -1),
                        "loudness": feat.get("loudness", -10),
                        "mode": feat.get("mode", 1),
                        "speechiness": feat.get("speechiness", 0.0),
                        "acousticness": feat.get("acousticness", 0.5),
                        "instrumentalness": feat.get("instrumentalness", 0.0),
                        "liveness": feat.get("liveness", 0.1),
                        "valence": feat.get("valence", 0.5),
                        "tempo": feat.get("tempo", 120),
                        "duration_ms": feat.get("duration_ms", 0),
                        "time_signature": feat.get("time_signature", 4)
                    }
            print(f"  ✓ Batch {i//100 + 1}: {len([f for f in features if f])} tracks")
        time.sleep(0.2)  # Rate limiting (increased from 0.1)
    except Exception as e:
        print(f"⚠ Warning: Could not fetch audio features for batch {i//100 + 1}")
        print(f"  Error type: {type(e).__name__}")
        if "403" in str(e) or "Forbidden" in str(e):
            print(f"  → This is a Spotify API authentication issue.")
            print(f"  → The endpoint is public but requires a valid token.")
            print(f"  → Try: rm .spotify_cache && python phase1_data_collection.py")
        # Continue with defaults for this batch

# Enrich song data with audio features
for song_id, song_data in songs.items():
    if song_id in audio_features_map:
        song_data["audio_features"] = audio_features_map[song_id]
    else:
        # Default features if not available
        song_data["audio_features"] = {
            "danceability": 0.5, "energy": 0.5, "key": -1, "loudness": -10,
            "mode": 1, "speechiness": 0.0, "acousticness": 0.5,
            "instrumentalness": 0.0, "liveness": 0.1, "valence": 0.5,
            "tempo": 120, "duration_ms": song_data.get("duration_ms", 0),
            "time_signature": 4
        }

# Fetch artist details (genres)
print("Fetching artist details...")
artist_ids = list(artists.keys())
for i in range(0, len(artist_ids), 50):  # Spotify allows 50 artists per request
    batch = artist_ids[i:i+50]
    try:
        # Use retry wrapper for artists
        def fetch_artists():
            return sp.artists(batch)
        
        artist_details = fetch_with_retry(fetch_artists)
        
        if artist_details and "artists" in artist_details:
            for artist in artist_details["artists"]:
                if artist and artist.get("id"):
                    artists[artist["id"]].update({
                        "genres": artist.get("genres", []),
                        "popularity": artist.get("popularity", 0),
                        "followers": artist.get("followers", {}).get("total", 0)
                    })
            print(f"  ✓ Batch {i//50 + 1}: {len(artist_details['artists'])} artists")
        time.sleep(0.2)  # Rate limiting (increased from 0.1)
    except Exception as e:
        print(f"⚠ Warning: Could not fetch artist details for batch {i//50 + 1}")
        print(f"  Error type: {type(e).__name__}")
        if "403" in str(e) or "Forbidden" in str(e):
            print(f"  → This is a Spotify API authentication issue.")
            print(f"  → The endpoint is public but requires a valid token.")
            print(f"  → Try: rm .spotify_cache && python phase1_data_collection.py")
        # Continue with defaults for this batch

print("\n" + "="*60)

print("\n" + "="*60)

# Count what we successfully collected
songs_with_audio = sum(1 for s in songs.values() if "audio_features" in s and s["audio_features"].get("danceability") != 0.5)
artists_with_genres = sum(1 for a in artists.values() if a.get("genres"))

output = {
    "metadata": {
        "user_id": user["id"],
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "total_songs": len(songs),
        "total_interactions": len(interactions),
        "total_artists": len(artists),
        "songs_with_audio_features": songs_with_audio,
        "artists_with_genres": artists_with_genres
    },
    "interaction_dataset": interactions,
    "song_dataset": list(songs.values()),
    "artist_dataset": list(artists.values())
}

os.makedirs("data", exist_ok=True)

with open("data/phase1_output.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2)

print("✓ PHASE 1 COMPLETED")
print(f"  - Songs: {len(songs)}")
print(f"  - Interactions: {len(interactions)}")
print(f"  - Artists: {len(artists)}")
print(f"  - Songs with audio features: {songs_with_audio}/{len(songs)}")
print(f"  - Artists with genres: {artists_with_genres}/{len(artists)}")
print("="*60)

# Provide troubleshooting tips if data is incomplete
if songs_with_audio == 0:
    print("\n⚠ TROUBLESHOOTING: No audio features collected")
    print("  Possible causes:")
    print("  1. Spotify API 403 Forbidden error")
    print("  2. Invalid or expired authentication token")
    print("  3. Spotify app not properly configured")
    print("\n  Solutions:")
    print("  1. Delete .spotify_cache file and re-run")
    print("  2. Check your Spotify Developer Dashboard settings")
    print("  3. Verify SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in .env")
    print("  4. Make sure your Spotify app is in 'Development Mode'")
    print("\n  Note: The system will use default audio features (0.5 for all values)")
    print("        Recommendations will still work but be less personalized.")
    print("="*60)

if artists_with_genres == 0:
    print("\n⚠ TROUBLESHOOTING: No artist genres collected")
    print("  Same solutions as above for audio features.")
    print("  Note: Genre information enhances recommendations but isn't required.")
    print("="*60)

print("\nNext step: Run 'python phase3_training.py' to train the model")
