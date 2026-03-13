import os
import json
import time
from datetime import datetime, timezone
# from dotenv import load_dotenv
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from spotipy.exceptions import SpotifyException

# ────────────────────────────────────────────────
# Load Environment Variables
# ────────────────────────────────────────────────
CLIENT_ID = "b9d68e6807de4a04825489a62731999e"
CLIENT_SECRET = "1e546cb82e1c4bf681f8d0a77a3f1a4f"
REDIRECT_URI = "http://127.0.0.1:8888/callback"

if not CLIENT_ID or not CLIENT_SECRET or not REDIRECT_URI:
    raise Exception("Missing Spotify credentials in .env file")

SCOPES = [
    "user-top-read",
    "user-read-recently-played",
    "user-read-playback-state",
    "user-library-read",
    "playlist-read-private",
    "playlist-read-collaborative",
    "user-follow-read"
]

# ────────────────────────────────────────────────
# Spotify Auth
# ────────────────────────────────────────────────
sp = spotipy.Spotify(
    auth_manager=SpotifyOAuth(
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        redirect_uri=REDIRECT_URI,
        scope=" ".join(SCOPES),
        open_browser=True,
        cache_path=".spotify_cache"
    )
)

# ────────────────────────────────────────────────
# Helper: Paginated Fetch
# ────────────────────────────────────────────────
def fetch_all_results(initial_result):
    results = initial_result.get("items", [])
    while initial_result.get("next"):
        try:
            initial_result = sp.next(initial_result)
            results.extend(initial_result.get("items", []))
            time.sleep(0.2)  # avoid rate limits
        except Exception as e:
            print(f"Pagination stopped due to error: {e}")
            break
    return results

# ────────────────────────────────────────────────
# Start Collection
# ────────────────────────────────────────────────
print("Starting full Spotify data collection...\n")

try:
    user = sp.current_user()
except Exception as e:
    raise Exception(f"Authentication failed: {e}")

data_dump = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "user_profile": user,
    "top_data": {},
    "recent_history": [],
    "saved_tracks": [],
    "playlists": [],
    "followed_artists": [],
    "current_playback": None,
    "audio_features_sample": [],
    "errors": []
}

# ────────────────────────────────────────────────
# 1️⃣ Top Tracks & Artists
# ────────────────────────────────────────────────
for time_range in ["long_term", "medium_term", "short_term"]:
    print(f"Fetching top data: {time_range}")
    try:
        top_tracks = sp.current_user_top_tracks(limit=50, time_range=time_range)
        top_artists = sp.current_user_top_artists(limit=50, time_range=time_range)

        data_dump["top_data"][f"{time_range}_tracks"] = top_tracks.get("items", [])
        data_dump["top_data"][f"{time_range}_artists"] = top_artists.get("items", [])
    except Exception as e:
        data_dump["errors"].append(f"Top data {time_range} failed: {str(e)}")

# ────────────────────────────────────────────────
# 2️⃣ Recently Played
# ────────────────────────────────────────────────
print("Fetching recently played...")
try:
    recent = sp.current_user_recently_played(limit=50)
    data_dump["recent_history"] = recent.get("items", [])
except Exception as e:
    data_dump["errors"].append(f"Recently played failed: {str(e)}")

# ────────────────────────────────────────────────
# 3️⃣ Saved Tracks
# ────────────────────────────────────────────────
print("Fetching saved tracks...")
try:
    saved = sp.current_user_saved_tracks(limit=50)
    data_dump["saved_tracks"] = fetch_all_results(saved)
except Exception as e:
    data_dump["errors"].append(f"Saved tracks failed: {str(e)}")

# ────────────────────────────────────────────────
# 4️⃣ Playlists + Tracks
# ────────────────────────────────────────────────
print("Fetching playlists...")
try:
    playlists = sp.current_user_playlists(limit=50)
    all_playlists = fetch_all_results(playlists)

    playlist_data = []

    for playlist in all_playlists:
        print(f"Fetching tracks for playlist: {playlist['name']}")

        try:
            tracks = sp.playlist_tracks(
                playlist["id"],
                limit=100,
                market="IN"  # helps avoid region restrictions
            )

            all_tracks = fetch_all_results(tracks)

            playlist_data.append({
                "playlist_info": playlist,
                "tracks": all_tracks
            })

        except SpotifyException as e:
            print(f"⚠ Skipping playlist '{playlist['name']}' due to 403/permission issue.")
            data_dump["errors"].append(
                f"Playlist {playlist['name']} failed: {str(e)}"
            )
            continue

    data_dump["playlists"] = playlist_data

except Exception as e:
    data_dump["errors"].append(f"Playlist fetching failed: {str(e)}")

# ────────────────────────────────────────────────
# 5️⃣ Followed Artists
# ────────────────────────────────────────────────
print("Fetching followed artists...")
try:
    followed = sp.current_user_followed_artists(limit=50)
    data_dump["followed_artists"] = followed.get("artists", {}).get("items", [])
except Exception as e:
    data_dump["errors"].append(f"Followed artists failed: {str(e)}")

# ────────────────────────────────────────────────
# 6️⃣ Current Playback
# ────────────────────────────────────────────────
print("Fetching current playback...")
try:
    data_dump["current_playback"] = sp.current_playback()
except Exception as e:
    data_dump["errors"].append(f"Current playback failed: {str(e)}")

# ────────────────────────────────────────────────
# 7️⃣ Audio Features (Optional / Restricted)
# ────────────────────────────────────────────────
print("Fetching audio features sample...")

track_ids = []
for item in data_dump["recent_history"]:
    track = item.get("track")
    if track and track.get("id"):
        track_ids.append(track["id"])

if track_ids:
    try:
        features = sp.audio_features(track_ids[:100])
        data_dump["audio_features_sample"] = features
    except Exception as e:
        data_dump["errors"].append(f"Audio features unavailable: {str(e)}")

# ────────────────────────────────────────────────
# Save JSON
# ────────────────────────────────────────────────
output_file = "spotify_full_data_dump_2026.json"

with open(output_file, "w", encoding="utf-8") as f:
    json.dump(data_dump, f, indent=2, ensure_ascii=False)

print(f"\nData saved to {output_file}")
print("Collection complete.")
