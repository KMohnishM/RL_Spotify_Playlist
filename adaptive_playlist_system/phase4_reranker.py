import pickle
import numpy as np
from collections import defaultdict
from sklearn.metrics.pairwise import cosine_similarity

print("Loading enhanced recommendation model...")
with open("models/embeddings.pkl", "rb") as f:
    model = pickle.load(f)

U_long = model["user_embedding"][0]
song_embeddings = model["song_embeddings"]
audio_embeddings = model["audio_embeddings"]
audio_features_matrix = model["audio_features_matrix"]
song_to_idx = model["song_to_idx"]
artist_to_idx = model.get("artist_to_idx", {})
song_to_artists = model.get("song_to_artists", {})
embed_dim = model.get("embed_dim", 128)

# Reverse mapping
idx_to_song = {v: k for k, v in song_to_idx.items()}

def compute_session_embedding(last_songs, decay_factor=0.7):
    """
    Compute session embedding with recency weighting.
    More recent songs have higher weight.
    """
    vecs = []
    weights = []
    
    for i, song_id in enumerate(reversed(last_songs[-10:])):  # Last 10 songs
        if song_id in song_to_idx:
            idx = song_to_idx[song_id]
            vecs.append(song_embeddings[idx])
            # Exponential decay: recent songs weighted more
            weights.append(decay_factor ** i)
    
    if len(vecs) == 0:
        return np.zeros_like(U_long)
    
    # Weighted average
    weights = np.array(weights) / sum(weights)
    session_emb = np.average(vecs, axis=0, weights=weights)
    return session_emb


def compute_audio_consistency(last_songs, candidate_audio):
    """
    Measure how well candidate matches recent audio characteristics.
    """
    if not last_songs:
        return 0.0
    
    recent_audio = []
    for song_id in last_songs[-5:]:  # Last 5 songs
        if song_id in song_to_idx:
            idx = song_to_idx[song_id]
            recent_audio.append(audio_features_matrix[idx])
    
    if not recent_audio:
        return 0.0
    
    avg_audio = np.mean(recent_audio, axis=0)
    # Cosine similarity between average recent audio and candidate
    similarity = np.dot(avg_audio, candidate_audio) / (
        np.linalg.norm(avg_audio) * np.linalg.norm(candidate_audio) + 1e-10
    )
    return float(similarity)


def compute_diversity_penalty(candidate_idx, already_recommended, diversity_threshold=0.8):
    """
    Penalize candidates too similar to already recommended songs.
    Implements Maximal Marginal Relevance (MMR) concept.
    """
    if not already_recommended:
        return 0.0
    
    candidate_emb = song_embeddings[candidate_idx]
    max_similarity = 0.0
    
    for rec_idx in already_recommended:
        rec_emb = song_embeddings[rec_idx]
        similarity = np.dot(candidate_emb, rec_emb) / (
            np.linalg.norm(candidate_emb) * np.linalg.norm(rec_emb) + 1e-10
        )
        max_similarity = max(max_similarity, similarity)
    
    # Penalize if too similar
    if max_similarity > diversity_threshold:
        return max_similarity - diversity_threshold
    return 0.0


def compute_artist_diversity_penalty(candidate_song_id, already_recommended_songs):
    """
    Penalize same artist appearing too frequently.
    """
    if not already_recommended_songs:
        return 0.0
    
    candidate_artist = song_to_artists.get(candidate_song_id)
    if not candidate_artist:
        return 0.0
    
    artist_count = sum(1 for song_id in already_recommended_songs 
                      if song_to_artists.get(song_id) == candidate_artist)
    
    # Penalize if artist already appears multiple times
    return min(artist_count * 0.2, 0.6)


def apply_feedback(song_id, feedback_type, feedback_state):
    """
    Update feedback state based on user interaction.
    feedback_type: 'like', 'dislike', 'skip'
    """
    if song_id not in song_to_idx:
        return
    
    idx = song_to_idx[song_id]
    
    if feedback_type == 'like':
        feedback_state['liked'].add(idx)
        feedback_state['disliked'].discard(idx)
    elif feedback_type == 'dislike':
        feedback_state['disliked'].add(idx)
        feedback_state['liked'].discard(idx)
    elif feedback_type == 'skip':
        feedback_state['skipped'].add(idx)


def compute_feedback_boost(candidate_idx, feedback_state):
    """
    Boost or penalize based on explicit user feedback.
    """
    boost = 0.0
    
    # Strong boost for liked song neighbors
    if feedback_state['liked']:
        liked_embs = song_embeddings[list(feedback_state['liked'])]
        candidate_emb = song_embeddings[candidate_idx]
        similarities = cosine_similarity([candidate_emb], liked_embs)[0]
        boost += np.max(similarities) * 0.5
    
    # Strong penalty for disliked song neighbors
    if feedback_state['disliked']:
        disliked_embs = song_embeddings[list(feedback_state['disliked'])]
        candidate_emb = song_embeddings[candidate_idx]
        similarities = cosine_similarity([candidate_emb], disliked_embs)[0]
        boost -= np.max(similarities) * 0.7
    
    # Mild penalty for skipped songs
    if candidate_idx in feedback_state['skipped']:
        boost -= 0.3
    
    return boost


def rank(last_songs=None, feedback_state=None, alpha=0.4, beta=0.3, gamma=0.15, 
         delta=0.1, epsilon=0.05, top_k=20, diversity_mode=True):
    """
    Advanced re-ranking with multiple signals.
    
    Parameters:
    - last_songs: Recent session songs
    - feedback_state: Dict with 'liked', 'disliked', 'skipped' sets
    - alpha: Long-term preference weight
    - beta: Session context weight
    - gamma: Audio consistency weight
    - delta: Diversity bonus weight
    - epsilon: Explicit feedback weight
    - top_k: Number of recommendations
    - diversity_mode: Enable diversity enforcement
    """
    if last_songs is None:
        last_songs = []
    
    if feedback_state is None:
        feedback_state = {'liked': set(), 'disliked': set(), 'skipped': set()}
    
    U_session = compute_session_embedding(last_songs)
    
    # First pass: compute base scores for all candidates
    candidate_scores = {}
    
    for song_id, idx in song_to_idx.items():
        # Skip if already in session
        if song_id in last_songs[-20:]:
            continue
        
        # Skip if explicitly disliked
        if idx in feedback_state['disliked']:
            continue
        
        song_emb = song_embeddings[idx]
        audio_emb = audio_embeddings[idx]
        audio_feat = audio_features_matrix[idx]
        
        # Component scores
        long_term_score = float(np.dot(U_long, song_emb))
        session_score = float(np.dot(U_session, song_emb))
        audio_score = compute_audio_consistency(last_songs, audio_feat)
        feedback_boost = compute_feedback_boost(idx, feedback_state)
        
        # Combined base score
        base_score = (
            alpha * long_term_score +
            beta * session_score +
            gamma * audio_score +
            epsilon * feedback_boost
        )
        
        candidate_scores[song_id] = {
            'base_score': base_score,
            'long_term': long_term_score,
            'session': session_score,
            'audio': audio_score,
            'feedback': feedback_boost,
            'idx': idx
        }
    
    # Second pass: iterative selection with diversity
    final_recommendations = []
    recommended_indices = []
    recommended_songs = []
    
    for position in range(top_k):
        best_song = None
        best_final_score = -float('inf')
        
        for song_id, scores in candidate_scores.items():
            if song_id in recommended_songs:
                continue
            
            idx = scores['idx']
            base_score = scores['base_score']
            
            # Apply diversity penalties
            if diversity_mode:
                diversity_penalty = compute_diversity_penalty(idx, recommended_indices)
                artist_penalty = compute_artist_diversity_penalty(song_id, recommended_songs)
                
                # Position-based diversity bonus (more diversity later in list)
                diversity_bonus = delta * (position / top_k) * (1 - diversity_penalty)
                
                final_score = base_score + diversity_bonus - diversity_penalty - artist_penalty
            else:
                final_score = base_score
            
            if final_score > best_final_score:
                best_final_score = final_score
                best_song = song_id
        
        if best_song:
            final_recommendations.append((best_song, best_final_score))
            recommended_indices.append(candidate_scores[best_song]['idx'])
            recommended_songs.append(best_song)
    
    return final_recommendations


# State management for feedback (in production, this would be in Redis/database)
_session_feedback = defaultdict(lambda: {'liked': set(), 'disliked': set(), 'skipped': set()})

def get_feedback_state(session_id="default"):
    return _session_feedback[session_id]

def update_feedback(session_id, song_id, feedback_type):
    apply_feedback(song_id, feedback_type, _session_feedback[session_id])


if __name__ == "__main__":
    print("Enhanced re-ranking engine ready.")
    print(f"Model: {embed_dim}D embeddings, {len(song_to_idx)} songs")
    print("Features: Long-term + Session + Audio + Diversity + Feedback")
    example = rank([], top_k=10)
    print(f"Example recommendations: {len(example)} songs")
