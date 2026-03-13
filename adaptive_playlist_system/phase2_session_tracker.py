import time
import os
from dotenv import load_dotenv
import spotipy
from spotipy.oauth2 import SpotifyOAuth

load_dotenv()

# Build the auth manager separately so we can inspect/debug the auth URL
auth_manager = SpotifyOAuth(
    client_id=os.getenv("SPOTIFY_CLIENT_ID"),
    client_secret=os.getenv("SPOTIFY_CLIENT_SECRET"),
    redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI"),
    scope="user-read-playback-state",
    cache_path=".spotify_cache"
)

# Debug: print masked client id and redirect URI to help diagnose OAuth issues
cid = os.getenv("SPOTIFY_CLIENT_ID") or ""
masked_cid = (cid[:4] + "...") if cid else "(not set)"
print(f"Using SPOTIFY_CLIENT_ID={masked_cid}")
print(f"Using SPOTIFY_REDIRECT_URI={os.getenv('SPOTIFY_REDIRECT_URI')}")

try:
    auth_url = auth_manager.get_authorize_url()
    print("Spotify authorize URL:", auth_url)
except Exception as e:
    print("Couldn't build authorize URL:", e)

sp = spotipy.Spotify(auth_manager=auth_manager)

print("Tracking session...")

last_track = None

    try:
        while True:
            try:
                playback = sp.current_playback()
            except Exception as e:
                print("Error calling current_playback():", type(e), e)
                print("If this is an OAuth error, check the authorize URL above and that .env values match your Spotify app settings.")
                raise

            if playback and playback.get("item"):
                track_id = playback["item"].get("id")
                progress = playback.get("progress_ms", 0)
                duration = playback["item"].get("duration_ms", 1)

                if last_track and track_id and track_id != last_track:
                    ratio = progress / duration if duration else 0
                    skipped = ratio < 0.3
                    print(f"Track {last_track} skipped={skipped}")

                last_track = track_id

            time.sleep(5)
    except KeyboardInterrupt:
        print("Stopping session tracker")
