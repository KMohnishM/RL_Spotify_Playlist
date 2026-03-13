# Real-Time Adaptive Playlist Recommendation System v2.0

## 🎯 Overview

A production-grade hybrid recommendation system that combines:
- **Collaborative Filtering**: Learns from user listening history
- **Content-Based Filtering**: Analyzes audio features (danceability, energy, valence, etc.)
- **Session-Aware Adaptation**: Captures mood shifts in real-time
- **Explicit Feedback Integration**: Like/dislike/skip detection
- **Diversity Optimization**: Prevents filter bubbles with MMR-style re-ranking
- **Explainability**: Detailed score decomposition and natural language explanations

---

## 🚀 What's New in v2.0

### Enhanced ML Architecture
- ✅ **128D embeddings** (up from 64D) for richer representations
- ✅ **Audio feature integration**: 11-dimensional audio vectors (danceability, energy, valence, tempo, acousticness, etc.)
- ✅ **Hybrid neural network**: Deep layers with dropout for regularization
- ✅ **Artist embeddings**: Captures artist similarity and loyalty
- ✅ **Genre encoding**: Multi-genre support
- ✅ **Negative sampling**: Uses actual skips and dislikes for better training

### Advanced Re-Ranking
- ✅ **Multi-factor scoring**:
  - α (0.4): Long-term preference
  - β (0.3): Session context
  - γ (0.15): Audio consistency
  - δ (0.1): Diversity bonus
  - ε (0.05): Feedback influence
- ✅ **Maximal Marginal Relevance (MMR)**: Prevents repetitive recommendations
- ✅ **Artist diversity**: Limits same artist appearing too frequently
- ✅ **Recency weighting**: Recent songs have higher session influence

### Explainability
- ✅ **Score decomposition**: Shows contribution % of each factor
- ✅ **Natural language explanations**: User-friendly descriptions
- ✅ **Audio profile descriptions**: "high-energy, upbeat, danceable"
- ✅ **Batch insights**: Identifies dominant factors across recommendations

### Feedback & Session Management
- ✅ **Skip detection**: Automatic detection if <30% of song played
- ✅ **Explicit feedback**: Like/dislike endpoints
- ✅ **Session tracking**: Monitors engagement and skip rates
- ✅ **Real-time state**: Session-specific feedback influences recommendations

---

## 📋 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (Future)                       │
│          React/Next.js with WebSocket updates               │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                 API Layer (FastAPI)                         │
│  /recommend | /feedback | /explain | /session/stats        │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┼────────────┐
        ▼            ▼            ▼
┌──────────────┐ ┌──────────┐ ┌────────────────┐
│  Re-Ranker   │ │ Explain  │ │ Session Utils  │
│  (Phase 4)   │ │(Phase 5) │ │ Skip Detection │
└──────┬───────┘ └────┬─────┘ └────────────────┘
       │              │
       └──────┬───────┘
              ▼
┌─────────────────────────────────────┐
│    Hybrid ML Model (Phase 3)        │
│  - User Embedding (128D)            │
│  - Song Embeddings (128D)           │
│  - Artist Embeddings (128D)         │
│  - Audio Feature Projection (11D)   │
│  - Deep Scoring Network (3 layers)  │
└─────────────────────────────────────┘
              ▲
              │
┌─────────────────────────────────────┐
│   Data Collection (Phase 1)         │
│  - Recently Played (Spotify API)    │
│  - Top Tracks (implicit likes)      │
│  - Audio Features (11 dimensions)   │
│  - Artist Details (genres, pop.)    │
└─────────────────────────────────────┘
```

---

## 🛠️ Installation & Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Spotify API Setup

Create a Spotify Developer App at https://developer.spotify.com/dashboard

**Important Spotify API Notes:**
- ✅ Audio features available for up to **100 tracks per request**
- ✅ Recently played: **50 tracks max**
- ✅ Top tracks: **50 tracks max per time range**
- ✅ Artist details: **50 artists per request**
- ⚠️ Rate limiting: ~180 requests per minute

Copy `.env.example` to `.env` and fill in:

```env
SPOTIFY_CLIENT_ID=your_client_id
SPOTIFY_CLIENT_SECRET=your_client_secret
SPOTIFY_REDIRECT_URI=http://localhost:8888/callback
```

### 3. Collect Data & Train Model

```bash
# Phase 1: Collect user data + audio features + artist info
python phase1_data_collection.py

# Phase 3: Train hybrid model with 128D embeddings
python phase3_training.py
```

**Expected Output:**
```
✓ Phase 1 completed: 80 songs, 100 interactions, 45 artists
✓ Audio features collected for Spotify tracks
✓ Phase 3 completed: Hybrid model trained with 128D embeddings
```

### 4. Start API Server

```bash
uvicorn api_server:app --reload
```

API docs available at: http://127.0.0.1:8000/docs

---

## 📡 API Endpoints

### GET `/recommend`

Get personalized recommendations with full customization.

**Parameters:**
- `last_songs` (string): Comma-separated song IDs from current session
- `session_id` (string): Session identifier (default: "default")
- `top_k` (int): Number of recommendations (1-50, default: 20)
- `diversity_mode` (bool): Enable diversity optimization (default: true)
- `include_audio` (bool): Include audio features in response (default: false)
- `alpha` (float): Long-term weight (0-1, default: 0.4)
- `beta` (float): Session weight (0-1, default: 0.3)
- `gamma` (float): Audio weight (0-1, default: 0.15)
- `epsilon` (float): Feedback weight (0-1, default: 0.05)

**Example:**
```bash
curl "http://127.0.0.1:8000/recommend?last_songs=song1,song2&top_k=10&diversity_mode=true"
``````

**Response:**
```json
{
  "session_id": "default",
  "recommendations": [
    {
      "song_id": "3hJblfuS3lqQ5q9txSyfOA",
      "name": "Song Name",
      "artists": ["Artist Name"],
      "popularity": 75,
      "score": 0.8245
    }
  ],
  "session_context": {
    "recent_songs_count": 2,
    "diversity_enabled": true,
    "weights": {...}
  }
}
```

### POST `/feedback`

Submit explicit user feedback.

**Body:**
```json
{
  "session_id": "session_123",
  "song_id": "song_xyz",
  "feedback_type": "like"  // or "dislike" or "skip"
}
```

### GET `/explain/{song_id}`

Get detailed explanation for a recommendation.

**Example:**
```bash
curl "http://127.0.0.1:8000/explain/song_xyz?last_songs=song1,song2&session_id=default"
```

**Response:**
```json
{
  "song_id": "song_xyz",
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
  "audio_profile": "high-energy, upbeat, danceable"
}
```

### POST `/interaction`

Log listening interaction with automatic skip detection.

**Body:**
```json
{
  "session_id": "session_123",
  "user_id": "user_456",
  "song_id": "song_xyz",
  "played_ms": 45000,
  "duration_ms": 200000,
  "liked": true
}
```

### GET `/session/{session_id}/stats`

Get session statistics and engagement metrics.

---

## 🧪 Testing the System

1. **Get cold-start recommendations:**
```bash
curl "http://127.0.0.1:8000/recommend"
```

2. **Simulate a session:**
```bash
# Listen to some songs
curl "http://127.0.0.1:8000/recommend?last_songs=song1,song2,song3"
```

3. **Submit feedback:**
```bash
curl -X POST "http://127.0.0.1:8000/feedback" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"test","song_id":"song4","feedback_type":"like"}'
```

4. **Get explanations:**
```bash
curl "http://127.0.0.1:8000/explain/song5?last_songs=song1,song2"
```

---

## 📊 Model Performance

### Improvements Over v1.0

| Metric | v1.0 (Basic BPR) | v2.0 (Hybrid) | Improvement |
|--------|------------------|---------------|-------------|
| Embedding Dimension | 64 | 128 | +100% |
| Features Used | ID only | ID + Audio + Artist | +200% |
| Model Depth | 1 layer | 4 layers | +300% |
| Diversity | None | MMR + Artist | ✓ |
| Explainability | 2 factors | 4 factors + NL | ✓ |
| Feedback Loop | None | Real-time | ✓ |

---

## 🎓 Key ML Concepts Implemented

### 1. Bayesian Personalized Ranking (BPR)
Learns to rank liked songs higher than disliked/random songs.

### 2. Hybrid Filtering
Combines collaborative (user-song interactions) with content-based (audio features).

### 3. Maximal Marginal Relevance (MMR)
Iterative selection that balances relevance and diversity:
```
Score(i) = α·Relevance(i) - β·max_j Similarity(i,j)
```

### 4. Session-Based Recommendation
Exponential decay weighting: Recent songs weighted more in session embedding.

### 5. Multi-Task Learning
Single model optimizes for multiple objectives (preference, audio similarity, diversity).

---

## 🔒 Spotify API Restrictions & Best Practices

### Rate Limits
- **180 requests/minute** per app
- Implement backoff for 429 errors
- Cache audio features (they rarely change)

### Data Limits
- Recently played: 50 tracks
- Top tracks: 50 per time range (short/medium/long)
- Audio features: 100 tracks per request
- Artist details: 50 per request

### Recommendations
- ✅ Batch API calls when possible
- ✅ Use pagination for large datasets
- ✅ Cache embeddings locally
- ✅ Implement exponential backoff
- ⚠️ Never expose client secret in frontend

---

## 🚧 Future Enhancements

### Planned for v3.0
- [ ] Transformer-based session encoder (attention mechanism)
- [ ] Multi-user collaborative filtering
- [ ] Contextual bandits for exploration-exploitation
- [ ] Temporal features (time of day, day of week)
- [ ] Playlist-level optimization (energy flow, transitions)
- [ ] A/B testing framework
- [ ] WebSocket for real-time updates
- [ ] Frontend dashboard (React)
- [ ] PostgreSQL + Redis backend
- [ ] Docker deployment

---

## 📚 File Structure

```
adaptive_playlist_system/
├── phase1_data_collection.py    # Data collection with audio features
├── phase2_session_tracker.py    # (Legacy) Spotify playback monitoring
├── session_utils.py             # NEW: Skip detection & session management
├── phase3_training.py           # Hybrid model training (128D)
├── phase4_reranker.py           # Advanced re-ranking with diversity
├── phase5_explainability.py     # Detailed explanations
├── api_server.py                # FastAPI with full endpoints
├── requirements.txt             # Python dependencies
├── README.md                    # This file
├── data/
│   └── phase1_output.json       # Collected user data
└── models/
    ├── embeddings.pkl           # Trained embeddings
    └── full_model.pth           # Complete model checkpoint
```

---

## 🤝 Contributing

This is a prototype demonstrating:
- Hybrid recommendation systems
- Real-time adaptive ranking
- Explainable AI
- Session-aware modeling
- Production-ready API design

Feel free to extend with:
- Frontend implementation
- Database integration
- More sophisticated session models (Transformers, GRU)
- Multi-objective optimization
- Contextual bandits

---

## 📄 License

Educational/Research prototype. Spotify data usage must comply with Spotify Developer Terms of Service.

---

## 🎵 Built With

- **Spotipy**: Spotify Web API wrapper
- **PyTorch**: Deep learning framework
- **FastAPI**: Modern Python API framework
- **scikit-learn**: ML utilities (cosine similarity, etc.)
- **NumPy**: Numerical computing

---

**Version**: 2.0  
**Status**: Production-ready prototype  
**Architecture**: Hybrid Collaborative + Content-Based Filtering  
**Explainability**: Full score decomposition + Natural language
