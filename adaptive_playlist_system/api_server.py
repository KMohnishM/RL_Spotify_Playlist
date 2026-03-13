from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
import json
import os
from phase4_reranker import rank, get_feedback_state, update_feedback
from phase5_explainability import explain, explain_batch
from session_utils import get_session_tracker

app = FastAPI(
    title="Adaptive Playlist Recommendation API",
    description="Real-time adaptive music recommendations with explainability",
    version="2.0"
)

# Load song metadata
SONG_DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "phase1_output.json")
songs_by_id = {}
artists_by_id = {}

if os.path.exists(SONG_DATA_PATH):
    try:
        with open(SONG_DATA_PATH, "r", encoding="utf-8") as f:
            pdata = json.load(f)
            for s in pdata.get("song_dataset", []):
                songs_by_id[s.get("song_id")] = s
            for a in pdata.get("artist_dataset", []):
                artists_by_id[a.get("artist_id")] = a
    except Exception:
        songs_by_id = {}
        artists_by_id = {}

# Session tracker
tracker = get_session_tracker()


# Request/Response Models
class FeedbackRequest(BaseModel):
    session_id: str = "default"
    song_id: str
    feedback_type: str  # 'like', 'dislike', 'skip'


class InteractionRequest(BaseModel):
    session_id: str = "default"
    user_id: str
    song_id: str
    played_ms: int
    duration_ms: int
    liked: Optional[bool] = None
    disliked: Optional[bool] = None


def _map_recommendations(ranked_list, include_audio=False):
    """Map recommendations with metadata."""
    out = []
    for song_id, score in ranked_list:
        meta = songs_by_id.get(song_id, {})
        rec = {
            "song_id": song_id,
            "name": meta.get("name"),
            "artists": meta.get("artist_names", []),
            "artist_ids": meta.get("artist_ids", []),
            "duration_ms": meta.get("duration_ms"),
            "popularity": meta.get("popularity"),
            "explicit": meta.get("explicit"),
            "score": round(score, 4)
        }
        if include_audio:
            rec["audio_features"] = meta.get("audio_features", {})
        out.append(rec)
    return out


@app.get("/")
def root():
    return {
        "service": "Adaptive Playlist Recommendation System",
        "version": "2.0",
        "features": [
            "Hybrid collaborative + content-based filtering",
            "Session-aware recommendations",
            "Audio feature integration",
            "Diversity and freshness optimization",
            "Explicit feedback (like/dislike)",
            "Skip detection",
            "Detailed explainability"
        ],
        "endpoints": [
            "GET /recommend - Get personalized recommendations",
            "POST /feedback - Submit like/dislike/skip",
            "POST /interaction - Log listening interaction",
            "GET /explain/{song_id} - Get explanation for recommendation",
            "GET /explain/batch - Get batch explanations",
            "GET /session/{session_id}/stats - Get session statistics"
        ]
    }


@app.get("/recommend")
def recommend(
    last_songs: str = "",
    session_id: str = "default",
    top_k: int = Query(default=20, ge=1, le=50),
    diversity_mode: bool = True,
    include_audio: bool = False,
    alpha: float = Query(default=0.4, ge=0, le=1),
    beta: float = Query(default=0.3, ge=0, le=1),
    gamma: float = Query(default=0.15, ge=0, le=1),
    epsilon: float = Query(default=0.05, ge=0, le=1)
):
    """
    Get personalized recommendations.
    
    Parameters:
    - last_songs: Comma-separated list of recent song IDs
    - session_id: Session identifier for feedback tracking
    - top_k: Number of recommendations (1-50)
    - diversity_mode: Enable diversity optimization
    - include_audio: Include audio features in response
    - alpha: Long-term preference weight
    - beta: Session context weight
    - gamma: Audio similarity weight
    - epsilon: Feedback influence weight
    """
    last_songs_list = [s.strip() for s in last_songs.split(",") if s.strip()]
    feedback_state = get_feedback_state(session_id)
    
    try:
        ranked = rank(
            last_songs=last_songs_list,
            feedback_state=feedback_state,
            alpha=alpha,
            beta=beta,
            gamma=gamma,
            epsilon=epsilon,
            top_k=top_k,
            diversity_mode=diversity_mode
        )
        
        return {
            "session_id": session_id,
            "recommendations": _map_recommendations(ranked, include_audio),
            "session_context": {
                "recent_songs_count": len(last_songs_list),
                "diversity_enabled": diversity_mode,
                "weights": {
                    "long_term": alpha,
                    "session": beta,
                    "audio": gamma,
                    "feedback": epsilon
                }
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recommendation error: {str(e)}")


@app.post("/feedback")
def submit_feedback(request: FeedbackRequest):
    """
    Submit explicit user feedback (like/dislike/skip).
    
    This updates the session feedback state and influences future recommendations.
    """
    if request.feedback_type not in ['like', 'dislike', 'skip']:
        raise HTTPException(status_code=400, detail="feedback_type must be 'like', 'dislike', or 'skip'")
    
    try:
        update_feedback(request.session_id, request.song_id, request.feedback_type)
        feedback_state = get_feedback_state(request.session_id)
        
        return {
            "status": "success",
            "session_id": request.session_id,
            "song_id": request.song_id,
            "feedback_type": request.feedback_type,
            "session_feedback_summary": {
                "liked_count": len(feedback_state['liked']),
                "disliked_count": len(feedback_state['disliked']),
                "skipped_count": len(feedback_state['skipped'])
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Feedback error: {str(e)}")


@app.post("/interaction")
def log_interaction(request: InteractionRequest):
    """
    Log a listening interaction with automatic skip detection.
    
    This combines playback monitoring with feedback tracking.
    """
    try:
        interaction = tracker.log_interaction(
            user_id=request.user_id,
            song_id=request.song_id,
            played_ms=request.played_ms,
            duration_ms=request.duration_ms,
            liked=request.liked,
            disliked=request.disliked
        )
        
        # Add to session
        tracker.add_to_session(request.user_id, interaction)
        
        # Update feedback state if needed
        if interaction['skipped']:
            update_feedback(request.session_id, request.song_id, 'skip')
        if request.liked:
            update_feedback(request.session_id, request.song_id, 'like')
        if request.disliked:
            update_feedback(request.session_id, request.song_id, 'dislike')
        
        return {
            "status": "success",
            "interaction": interaction,
            "session_id": request.session_id
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Interaction logging error: {str(e)}")


@app.get("/explain/{song_id}")
def explanation(
    song_id: str,
    last_songs: str = "",
    session_id: str = "default"
):
    """
    Get detailed explanation for why a song was recommended.
    
    Returns score decomposition and natural language explanation.
    """
    last_songs_list = [s.strip() for s in last_songs.split(",") if s.strip()]
    feedback_state = get_feedback_state(session_id)
    
    try:
        expl = explain(song_id, last_songs_list, feedback_state)
        return expl
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Explanation error: {str(e)}")


@app.get("/explain/batch")
def batch_explanation(
    song_ids: str,
    last_songs: str = "",
    session_id: str = "default",
    top_n: int = Query(default=5, ge=1, le=10)
):
    """
    Get explanations for multiple recommendations with insights.
    
    Parameters:
    - song_ids: Comma-separated list of song IDs to explain
    - last_songs: Recent session context
    - session_id: Session identifier
    - top_n: Number of songs to explain (1-10)
    """
    song_ids_list = [s.strip() for s in song_ids.split(",") if s.strip()]
    last_songs_list = [s.strip() for s in last_songs.split(",") if s.strip()]
    feedback_state = get_feedback_state(session_id)
    
    try:
        insights = explain_batch(song_ids_list, last_songs_list, feedback_state, top_n)
        return insights
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Batch explanation error: {str(e)}")


@app.get("/session/{session_id}/stats")
def session_stats(session_id: str, user_id: str = "default_user"):
    """
    Get statistics for a listening session.
    
    Returns engagement metrics and behavior summary.
    """
    stats = tracker.get_session_stats(user_id)
    feedback_state = get_feedback_state(session_id)
    
    if not stats:
        return {
            "session_id": session_id,
            "status": "no_active_session",
            "feedback_summary": {
                "liked_count": len(feedback_state['liked']),
                "disliked_count": len(feedback_state['disliked']),
                "skipped_count": len(feedback_state['skipped'])
            }
        }
    
    return {
        "session_id": session_id,
        "stats": stats,
        "feedback_summary": {
            "liked_count": len(feedback_state['liked']),
            "disliked_count": len(feedback_state['disliked']),
            "skipped_count": len(feedback_state['skipped'])
        }
    }


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "model_loaded": len(songs_by_id) > 0,
        "songs_available": len(songs_by_id),
        "artists_available": len(artists_by_id)
    }
