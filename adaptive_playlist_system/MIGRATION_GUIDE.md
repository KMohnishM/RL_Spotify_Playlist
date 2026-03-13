# Migration Guide: v1.0 → v2.0

## 🎯 What Changed

Your recommendation system has been upgraded from a basic BPR model to a production-grade hybrid system with:
- **128D embeddings** (previously 64D)
- **Audio feature integration** (11 dimensions)
- **Diversity optimization** (MMR algorithm)
- **Explicit feedback** (like/dislike/skip)
- **Advanced explainability** (4 factors + natural language)

---

## 🚀 Quick Start (New Workflow)

### Step 1: Recollect Data with Audio Features

```bash
cd adaptive_playlist_system
python phase1_data_collection.py
```

**What's New:**
- Now collects audio features (danceability, energy, valence, etc.)
- Fetches top tracks as implicit positive signals
- Gathers artist genres and metadata
- Batch processes up to 100 tracks per Spotify API request

**Expected Output:**
```
✓ Phase 1 completed: 80 songs, 100 interactions, 45 artists
✓ Audio features collected for Spotify tracks
```

---

### Step 2: Retrain with Enhanced Model

```bash
python phase3_training.py
```

**What's New:**
- Hybrid architecture (collaborative + content-based)
- 128D embeddings (richer representations)
- Deep neural network (3 hidden layers)
- Negative sampling from actual skips/dislikes
- Artist embeddings
- Audio feature projection

**Expected Output:**
```
Training hybrid model with 80 songs, 45 artists, 15 genres
Embedding dim: 128, Hidden dim: 256
Epoch 50/50, Loss: 0.1234
✓ Phase 3 completed: Hybrid model trained with 128D embeddings
✓ Model saved to models/ directory
```

**Training Time:** ~1-2 minutes for 50 epochs (depending on dataset size)

---

### Step 3: Start Enhanced API Server

```bash
uvicorn api_server:app --reload
```

Visit: http://127.0.0.1:8000/docs for interactive API documentation

---

## 📡 API Changes

### OLD (v1.0):

```bash
# Basic recommendation
curl "http://127.0.0.1:8000/recommend?last_songs=song1,song2"

# Basic explanation  
curl "http://127.0.0.1:8000/explain/song_id?last_songs=song1,song2"
```

### NEW (v2.0):

```bash
# Recommendation with diversity and custom weights
curl "http://127.0.0.1:8000/recommend?last_songs=song1,song2&top_k=20&diversity_mode=true&alpha=0.4&beta=0.3"

# Detailed explanation with score decomposition
curl "http://127.0.0.1:8000/explain/song_id?last_songs=song1,song2&session_id=my_session"

# NEW: Submit feedback
curl -X POST "http://127.0.0.1:8000/feedback" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"my_session","song_id":"song_xyz","feedback_type":"like"}'

# NEW: Log interactions with skip detection
curl -X POST "http://127.0.0.1:8000/interaction" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"my_session","user_id":"user123","song_id":"song_xyz","played_ms":45000,"duration_ms":200000,"liked":true}'

# NEW: Get session statistics
curl "http://127.0.0.1:8000/session/my_session/stats?user_id=user123"

# NEW: Batch explanations with insights
curl "http://127.0.0.1:8000/explain/batch?song_ids=song1,song2,song3&top_n=3"
```

---

## 🔄 Breaking Changes

### 1. Recommendation Response Format

**OLD:**
```json
{
  "recommendations": [
    {
      "song_id": "xyz",
      "name": "Song Name",
      "artist_ids": ["artist1"],
      "score": 0.82
    }
  ]
}
```

**NEW:**
```json
{
  "session_id": "default",
  "recommendations": [
    {
      "song_id": "xyz",
      "name": "Song Name",
      "artists": ["Artist Name"],  // Now includes names
      "artist_ids": ["artist1"],
      "popularity": 75,
      "explicit": false,
      "score": 0.8245
    }
  ],
  "session_context": {
    "recent_songs_count": 2,
    "diversity_enabled": true,
    "weights": {"long_term": 0.4, "session": 0.3, ...}
  }
}
```

### 2. Explanation Response Format

**OLD:**
```json
{
  "long_term_percent": 55.2,
  "session_percent": 44.8,
  "explanation": "Recommended due to long-term taste + recent listening shift."
}
```

**NEW:**
```json
{
  "song_id": "xyz",
  "song_name": "Example Song",
  "artists": ["Artist Name"],
  "explanation": "Recommended because it matches your long-term taste and fits your current listening session.",
  "score_breakdown": {
    "total_score": 0.825,
    "components": {
      "long_term_preference": {
        "score": 0.65,
        "weight": 0.4,
        "contribution_percent": 45.2,
        "description": "Based on your historical listening patterns"
      },
      "session_context": {...},
      "audio_similarity": {...},
      "feedback_influence": {...}
    }
  },
  "audio_profile": "high-energy, upbeat, danceable",
  "metadata": {...}
}
```

---

## 🎛️ New Parameters

### `/recommend` Endpoint

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `session_id` | string | "default" | **NEW**: Track feedback per session |
| `top_k` | int | 20 | **NEW**: 1-50 recommendations (was 10) |
| `diversity_mode` | bool | true | **NEW**: Enable MMR diversity |
| `include_audio` | bool | false | **NEW**: Include audio features in response |
| `alpha` | float | 0.4 | **NEW**: Long-term weight (was hardcoded 0.6) |
| `beta` | float | 0.3 | **NEW**: Session weight (was hardcoded 0.4) |
| `gamma` | float | 0.15 | **NEW**: Audio similarity weight |
| `epsilon` | float | 0.05 | **NEW**: Feedback influence weight |

### Score Composition

**OLD (v1.0):**
```
Score = 0.6·LongTerm + 0.4·Session
```

**NEW (v2.0):**
```
Score = α·LongTerm + β·Session + γ·Audio + ε·Feedback - DiversityPenalty
```

Where:
- **LongTerm**: Historical user preference (collaborative filtering)
- **Session**: Recent listening context (weighted by recency)
- **Audio**: Audio feature similarity to recent songs
- **Feedback**: Boost from likes, penalty from dislikes
- **Diversity**: MMR penalty for songs too similar to already recommended

---

## 📊 Performance Tuning

### Adjust Recommendation Diversity

**More diversity** (explore new music):
```bash
curl "http://127.0.0.1:8000/recommend?alpha=0.3&beta=0.2&gamma=0.2&diversity_mode=true"
```

**Less diversity** (stick to favorites):
```bash
curl "http://127.0.0.1:8000/recommend?alpha=0.6&beta=0.3&gamma=0.05&diversity_mode=false"
```

### Session-focused (mood adaptation):
```bash
curl "http://127.0.0.1:8000/recommend?alpha=0.2&beta=0.5&gamma=0.25"
```

### Audio-focused (similar vibe):
```bash
curl "http://127.0.0.1:8000/recommend?alpha=0.3&beta=0.2&gamma=0.4"
```

---

## 🧪 Testing the Improvements

### 1. Test Diversity

```bash
# Get 20 recommendations with diversity ON
curl "http://127.0.0.1:8000/recommend?top_k=20&diversity_mode=true" > diverse.json

# Get 20 recommendations with diversity OFF
curl "http://127.0.0.1:8000/recommend?top_k=20&diversity_mode=false" > similar.json

# Compare: diverse.json should have more varied artists and audio profiles
```

### 2. Test Feedback Loop

```bash
# 1. Get initial recommendations
curl "http://127.0.0.1:8000/recommend?session_id=test1&top_k=10"

# 2. Like a song
curl -X POST "http://127.0.0.1:8000/feedback" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"test1","song_id":"<song_from_above>","feedback_type":"like"}'

# 3. Get new recommendations (should favor similar songs)
curl "http://127.0.0.1:8000/recommend?session_id=test1&top_k=10"
```

### 3. Test Session Awareness

```bash
# Simulate a session with mood shift
curl "http://127.0.0.1:8000/recommend?last_songs=calm_song1,calm_song2" > calm.json
curl "http://127.0.0.1:8000/recommend?last_songs=energetic1,energetic2" > energetic.json

# Compare audio profiles in explanations
curl "http://127.0.0.1:8000/explain/batch?song_ids=<from_calm>&top_n=3"
curl "http://127.0.0.1:8000/explain/batch?song_ids=<from_energetic>&top_n=3"
```

---

## 🐛 Troubleshooting

### Error: "No songs found in data/phase1_output.json"

**Solution:** Run `python phase1_data_collection.py` first

---

### Error: "FileNotFoundError: models/embeddings.pkl"

**Solution:** Run `python phase3_training.py` to train the model

---

### Error: Recommendations are too repetitive

**Solution:**
1. Enable diversity mode: `diversity_mode=true`
2. Increase top_k: `top_k=30`
3. Adjust weights: Lower alpha, raise gamma

---

### Error: Audio features missing

**Solution:** Spotify API provides audio features for most tracks. If missing:
1. Check track is not local/podcast
2. Default features (0.5 for most) are used as fallback
3. This is normal for <5% of tracks

---

## 📈 Model Retraining

### When to Retrain

- After collecting significantly more data (50+ new interactions)
- After user feedback patterns change
- Weekly/monthly for active users

### How to Retrain

```bash
# 1. Recollect data (includes new interactions)
python phase1_data_collection.py

# 2. Retrain model (preserves old model as backup)
python phase3_training.py

# 3. Restart API server
# (or it auto-reloads if using --reload)
```

---

## 🎯 Spotify API Compliance

### New Features Respect Limits

| Feature | Spotify Limit | Our Implementation |
|---------|---------------|-------------------|
| Audio Features | 100 tracks/request | ✅ Batch by 100 |
| Recently Played | 50 tracks | ✅ Uses full 50 |
| Top Tracks | 50/time range | ✅ Uses medium_term |
| Artist Details | 50/request | ✅ Batch by 50 |
| Rate Limit | 180 req/min | ✅ 0.1s delays |

### Rate Limiting

The code includes `time.sleep(0.1)` between batches. For larger datasets:

```python
# In phase1_data_collection.py, increase delay if hitting rate limits
time.sleep(0.5)  # More conservative
```

---

## 🚀 Next Steps

1. **Collect more data** for better training
2. **Experiment with weights** (alpha, beta, gamma, epsilon)
3. **Test feedback loop** with actual usage
4. **Monitor session stats** to understand user behavior
5. **Build frontend** to visualize explanations

---

## 📚 Learn More

- **Collaborative Filtering**: [Wikipedia](https://en.wikipedia.org/wiki/Collaborative_filtering)
- **Content-Based Filtering**: Uses audio features to find similar songs
- **Bayesian Personalized Ranking**: Learns to rank preferred items higher
- **Maximal Marginal Relevance**: Balances relevance and diversity
- **Explainable AI**: Provides transparency in recommendations

---

**Need Help?** Check:
1. API docs: http://127.0.0.1:8000/docs
2. README.md for full documentation
3. Code comments in each phase file

---

**Version**: 2.0  
**Migration Status**: Complete ✅  
**Backwards Compatible**: No (but improved significantly!)
