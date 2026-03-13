# 🔧 Troubleshooting Guide

## Issue: HTTP 403 Forbidden - Audio Features

### Problem
```
HTTP Error for GET to https://api.spotify.com/v1/audio-features/
returned 403 due to None
```

### Root Cause
Spotify API is rejecting requests for audio features and artist details. This can happen due to:
1. **Expired/Invalid Token**: The cached authentication token is no longer valid
2. **Insufficient Scopes**: Missing required permissions
3. **App Not in Development Mode**: Spotify app settings issue
4. **Rate Limiting**: Too many requests (less common)

### Solutions

#### ✅ Solution 1: Delete Cache and Re-authenticate

```bash
# Delete the cached token
rm .spotify_cache

# Or on Windows
del .spotify_cache

# Re-run data collection (will prompt for login)
python phase1_data_collection.py
```

When prompted, **log in again** and authorize the app.

---

#### ✅ Solution 2: Verify Spotify App Settings

1. Go to https://developer.spotify.com/dashboard
2. Click on your app
3. Check **Settings**:
   - **Redirect URI**: Must match your `.env` file exactly
     - Example: `http://localhost:8888/callback`
   - **Development Mode**: Should be **ON** (not in production yet)
4. Click **Save**

---

#### ✅ Solution 3: Check Environment Variables

Verify your `.env` file:

```env
SPOTIFY_CLIENT_ID=your_actual_client_id_here
SPOTIFY_CLIENT_SECRET=your_actual_client_secret_here
SPOTIFY_REDIRECT_URI=http://localhost:8888/callback
```

**Common mistakes:**
- ❌ Spaces around `=` sign
- ❌ Quotes around values (not needed)
- ❌ Wrong redirect URI (must match dashboard exactly)
- ❌ Trailing slashes in redirect URI

---

#### ✅ Solution 4: Create New Spotify App

If above doesn't work, create a fresh Spotify app:

1. Go to https://developer.spotify.com/dashboard
2. Click **Create app**
3. Fill in:
   - **App name**: `My Playlist Recommender` (or anything)
   - **App description**: `Personal music recommendation system`
   - **Redirect URI**: `http://localhost:8888/callback`
   - **APIs used**: Web API
4. Click **Save**
5. Go to **Settings** → Copy **Client ID** and **Client Secret**
6. Update your `.env` file with new credentials
7. Delete `.spotify_cache`
8. Run `python phase1_data_collection.py`

---

## Issue: No Audio Features But Script Completes

### What's Happening

The script completed successfully but with:
```
Songs with audio features: 0/92
Artists with genres: 0/137
```

This means the system fell back to **default values**:
- Audio features: All set to 0.5 (neutral)
- Genres: Empty arrays

### Impact

**The system will still work**, but:
- ⚠️ Recommendations will be **less personalized** (no audio similarity)
- ⚠️ No genre-based filtering
- ⚠️ Relies only on collaborative filtering (play history)

### Fix

Follow **Solutions 1-4** above to enable audio features.

---

## Issue: Authentication Loop

### Problem
Browser keeps asking to log in repeatedly.

### Solution

1. **Check Redirect URI matches exactly**:
   - `.env`: `http://localhost:8888/callback`
   - Dashboard: `http://localhost:8888/callback`
   - Note: `http` vs `https` matters!
   - Note: Trailing `/` matters!

2. **Use the exact URL** Spotipy shows in terminal

3. **If using WSL/Linux**, make sure redirect URI is accessible

---

## Issue: Model Training Works Despite Missing Features

### Is This Normal?

**Yes!** The training will work because:
- We use **default audio features** (0.5 for all values)
- **Artist embeddings** still learn from interaction patterns
- **Collaborative filtering** works from song IDs alone

However, recommendations will be **less accurate** without real audio features.

---

## Testing If Audio Features Are Working

### Quick Check

After running `phase1_data_collection.py`, check the output:

```bash
# Look for this in data/phase1_output.json
head -50 adaptive_playlist_system/data/phase1_output.json
```

**Good output** (audio features present):
```json
{
  "song_id": "xyz",
  "audio_features": {
    "danceability": 0.735,
    "energy": 0.821,
    "valence": 0.612
  }
}
```

**Bad output** (defaults used):
```json
{
  "song_id": "xyz",
  "audio_features": {
    "danceability": 0.5,
    "energy": 0.5,
    "valence": 0.5
  }
}
```

---

## Spotify API Rate Limits

### Limits
- **180 requests per minute** per app
- **100 tracks** per audio features request
- **50 artists** per artist details request

### If You Hit Rate Limit

The code already includes:
- `time.sleep(0.1)` between batches
- Try-catch error handling

If you still hit limits:
```python
# In phase1_data_collection.py, increase delay
time.sleep(0.5)  # More conservative
```

---

## Common Spotify API Permission Scopes

Our app uses:
```python
"user-read-recently-played"   # Read play history
"user-top-read"               # Read top tracks
"user-library-read"           # Read saved tracks
"user-read-playback-state"    # Monitor playback
"user-read-currently-playing" # Current track
```

### Public Endpoints (No Special Scopes)
- `audio_features()` - Should work with any valid token
- `artists()` - Should work with any valid token

If these are giving 403, it's an **auth token issue**, not missing scopes.

---

## Complete Reset Procedure

If nothing else works:

```bash
# 1. Delete all cache
rm .spotify_cache
rm -rf __pycache__
rm -rf adaptive_playlist_system/__pycache__

# 2. Create new Spotify app at dashboard

# 3. Update .env with NEW credentials

# 4. Verify .env format (no spaces, no quotes)
cat .env

# 5. Re-run from scratch
python phase1_data_collection.py
```

---

## Still Not Working?

### Debug Checklist

- [ ] Deleted `.spotify_cache`
- [ ] Verified `.env` file is in correct location
- [ ] Checked redirect URI matches dashboard **exactly**
- [ ] Tried creating new Spotify app
- [ ] Checked Spotify app is in Development Mode
- [ ] Verified Internet connection
- [ ] Tried with different Spotify account

### Alternative: Use Existing Data

If you can't get audio features to work, you can still proceed with collaborative filtering only:

```bash
# Train without audio features (will use defaults)
python phase3_training.py

# Recommendations will work but be less personalized
```

The system will use:
- ✓ Collaborative filtering (play patterns)
- ✓ Session context
- ✗ Audio similarity (all 0.5, no signal)
- ✗ Genre information

---

## Known Spotify API Issues

### 1. New Apps Take Time
Sometimes newly created apps need 5-10 minutes before all endpoints work.

**Solution**: Wait 10 minutes and try again.

### 2. Podcast/Local Tracks
Audio features not available for:
- Podcasts
- Local files
- Some regional content

**Solution**: Normal, defaults used for these.

### 3. Regional Restrictions
Some tracks not available in all regions.

**Solution**: Script continues with available tracks.

---

## Success Indicators

You know it's working when you see:

```
✓ PHASE 1 COMPLETED
  - Songs: 92
  - Interactions: 100
  - Artists: 137
  - Songs with audio features: 87/92  ← Should be >80%
  - Artists with genres: 125/137      ← Should be >80%
```

If ratio is 0/92 or very low, follow troubleshooting above.

---

## Contact & Support

### Spotify Developer Forums
https://community.spotify.com/t5/Spotify-for-Developers/bd-p/Spotify_Developer

### Spotipy Documentation
https://spotipy.readthedocs.io/

### Check API Status
https://developer.spotify.com/status

---

**Last Updated**: February 18, 2026  
**Platform**: Windows/PowerShell  
**Python**: 3.8+
