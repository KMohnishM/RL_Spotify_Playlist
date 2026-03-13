import numpy as np
import json
from phase4_reranker import (
    U_long, song_embeddings, audio_embeddings, audio_features_matrix,
    song_to_idx, song_to_artists, compute_session_embedding,
    compute_audio_consistency, compute_feedback_boost
)

# Load song metadata for richer explanations
try:
    with open("data/phase1_output.json", "r", encoding="utf-8") as f:
        data = json.load(f)
        songs_metadata = {s["song_id"]: s for s in data.get("song_dataset", [])}
        artists_metadata = {a["artist_id"]: a for a in data.get("artist_dataset", [])}
except:
    songs_metadata = {}
    artists_metadata = {}


def get_audio_profile_description(audio_features):
    """Generate natural language description of audio characteristics."""
    descriptions = []
    
    danceability = audio_features.get("danceability", 0.5)
    energy = audio_features.get("energy", 0.5)
    valence = audio_features.get("valence", 0.5)
    acousticness = audio_features.get("acousticness", 0.5)
    tempo = audio_features.get("tempo", 120)
    
    # Energy level
    if energy > 0.7:
        descriptions.append("high-energy")
    elif energy < 0.3:
        descriptions.append("low-energy")
    
    # Mood
    if valence > 0.6:
        descriptions.append("upbeat")
    elif valence < 0.4:
        descriptions.append("melancholic")
    
    # Danceability
    if danceability > 0.7:
        descriptions.append("danceable")
    
    # Acousticness
    if acousticness > 0.7:
        descriptions.append("acoustic")
    elif acousticness < 0.2:
        descriptions.append("electronic")
    
    # Tempo
    if tempo > 140:
        descriptions.append("fast-paced")
    elif tempo < 90:
        descriptions.append("slow")
    
    return ", ".join(descriptions) if descriptions else "balanced"


def explain(song_id, last_songs=None, feedback_state=None, 
            alpha=0.4, beta=0.3, gamma=0.15, epsilon=0.05):
    """
    Provide detailed explanation for why a song was recommended.
    
    Returns:
        dict: Comprehensive explanation with score decomposition
    """
    if last_songs is None:
        last_songs = []
    
    if feedback_state is None:
        feedback_state = {'liked': set(), 'disliked': set(), 'skipped': set()}
    
    if song_id not in song_to_idx:
        return {"error": "song_id not in model"}
    
    idx = song_to_idx[song_id]
    song_emb = song_embeddings[idx]
    audio_feat = audio_features_matrix[idx]
    
    # Get session embedding
    U_session = compute_session_embedding(last_songs)
    
    # Component scores
    long_term_score = float(np.dot(U_long, song_emb))
    session_score = float(np.dot(U_session, song_emb))
    audio_score = compute_audio_consistency(last_songs, audio_feat)
    feedback_score = compute_feedback_boost(idx, feedback_state)
    
    # Total weighted score
    total_weighted = (
        alpha * long_term_score +
        beta * session_score +
        gamma * audio_score +
        epsilon * feedback_score
    )
    
    # Calculate percentages based on absolute contributions
    components = {
        'long_term': abs(alpha * long_term_score),
        'session': abs(beta * session_score),
        'audio': abs(gamma * audio_score),
        'feedback': abs(epsilon * feedback_score)
    }
    
    total_abs = sum(components.values())
    
    if total_abs == 0:
        percentages = {k: 25.0 for k in components.keys()}
    else:
        percentages = {k: round((v / total_abs) * 100, 1) for k, v in components.items()}
    
    # Get metadata for richer explanation
    metadata = songs_metadata.get(song_id, {})
    artist_ids = metadata.get("artist_ids", [])
    artist_names = metadata.get("artist_names", [])
    audio_features = metadata.get("audio_features", {})
    
    # Generate natural language explanation
    explanation_parts = []
    
    # Long-term preference
    if percentages['long_term'] > 30:
        if artist_names:
            explanation_parts.append(f"matches your long-term taste (you enjoy {artist_names[0]})")
        else:
            explanation_parts.append("aligns with your historical preferences")
    
    # Session context
    if percentages['session'] > 30 and last_songs:
        explanation_parts.append("fits your current listening session")
    
    # Audio similarity
    if percentages['audio'] > 20 and audio_features:
        audio_desc = get_audio_profile_description(audio_features)
        if last_songs:
            explanation_parts.append(f"shares similar {audio_desc} characteristics with recent songs")
        else:
            explanation_parts.append(f"has {audio_desc} qualities you typically enjoy")
    
    # Feedback influence
    if feedback_score > 0.2:
        explanation_parts.append("similar to songs you've liked")
    elif feedback_score < -0.2:
        explanation_parts.append("deliberately different from songs you've disliked")
    
    if not explanation_parts:
        explanation_parts.append("recommended based on your overall music profile")
    
    main_explanation = "Recommended because it " + " and ".join(explanation_parts) + "."
    
    # Build detailed response
    response = {
        "song_id": song_id,
        "song_name": metadata.get("name", "Unknown"),
        "artists": artist_names,
        "explanation": main_explanation,
        "score_breakdown": {
            "total_score": round(total_weighted, 3),
            "components": {
                "long_term_preference": {
                    "score": round(long_term_score, 3),
                    "weight": alpha,
                    "contribution_percent": percentages['long_term'],
                    "description": "Based on your historical listening patterns"
                },
                "session_context": {
                    "score": round(session_score, 3),
                    "weight": beta,
                    "contribution_percent": percentages['session'],
                    "description": "Based on your current session mood"
                },
                "audio_similarity": {
                    "score": round(audio_score, 3),
                    "weight": gamma,
                    "contribution_percent": percentages['audio'],
                    "description": "Based on audio features matching recent songs"
                },
                "feedback_influence": {
                    "score": round(feedback_score, 3),
                    "weight": epsilon,
                    "contribution_percent": percentages['feedback'],
                    "description": "Based on your likes and dislikes"
                }
            }
        },
        "audio_profile": get_audio_profile_description(audio_features) if audio_features else None,
        "metadata": {
            "popularity": metadata.get("popularity"),
            "duration_ms": metadata.get("duration_ms"),
            "explicit": metadata.get("explicit")
        }
    }
    
    return response


def explain_batch(song_ids, last_songs=None, feedback_state=None, top_n=5):
    """
    Explain multiple recommendations and identify the strongest factors.
    
    Returns:
        dict: Batch explanation with overall insights
    """
    explanations = []
    
    for song_id in song_ids[:top_n]:
        exp = explain(song_id, last_songs, feedback_state)
        if "error" not in exp:
            explanations.append(exp)
    
    if not explanations:
        return {"error": "No valid explanations"}
    
    # Aggregate insights
    avg_long_term = np.mean([e["score_breakdown"]["components"]["long_term_preference"]["contribution_percent"] 
                             for e in explanations])
    avg_session = np.mean([e["score_breakdown"]["components"]["session_context"]["contribution_percent"] 
                          for e in explanations])
    avg_audio = np.mean([e["score_breakdown"]["components"]["audio_similarity"]["contribution_percent"] 
                        for e in explanations])
    
    # Determine dominant factor
    factors = {
        "long_term_preference": avg_long_term,
        "session_context": avg_session,
        "audio_similarity": avg_audio
    }
    dominant_factor = max(factors, key=factors.get)
    
    insights = {
        "dominant_factor": dominant_factor,
        "average_contributions": {
            "long_term": round(avg_long_term, 1),
            "session": round(avg_session, 1),
            "audio": round(avg_audio, 1)
        },
        "explanations": explanations
    }
    
    return insights


if __name__ == "__main__":
    print("Enhanced explainability module ready.")
    print("Features:")
    print("- Detailed score decomposition")
    print("- Natural language explanations")
    print("- Audio profile descriptions")
    print("- Batch explanation with insights")
