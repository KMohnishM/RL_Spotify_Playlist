import json
import torch
import torch.nn as nn
import torch.optim as optim
import torch.nn.functional as F
import random
import pickle
import os
import numpy as np
from collections import defaultdict

print("Loading enhanced training data...")
with open("data/phase1_output.json", "r", encoding="utf-8") as f:
    data = json.load(f)

interactions = data.get("interaction_dataset", [])
songs_data = data.get("song_dataset", [])
artists_data = data.get("artist_dataset", [])

# Create mappings
song_ids = list({s["song_id"] for s in songs_data})
song_to_idx = {s: i for i, s in enumerate(song_ids)}

# Artist mappings
artist_ids = list({a["artist_id"] for a in artists_data})
artist_to_idx = {a: i for i, a in enumerate(artist_ids)}

# Genre mappings
all_genres = set()
for artist in artists_data:
    all_genres.update(artist.get("genres", []))
genre_list = sorted(list(all_genres))
genre_to_idx = {g: i for i, g in enumerate(genre_list)}

# Build audio features matrix
audio_features_matrix = []
song_to_artists = {}
for song in songs_data:
    idx = song_to_idx[song["song_id"]]
    features = song.get("audio_features", {})
    # 11-dimensional audio feature vector
    audio_vec = [
        features.get("danceability", 0.5),
        features.get("energy", 0.5),
        features.get("valence", 0.5),
        features.get("acousticness", 0.5),
        features.get("instrumentalness", 0.0),
        features.get("speechiness", 0.0),
        features.get("liveness", 0.1),
        features.get("loudness", -10) / -60.0,  # Normalize
        features.get("tempo", 120) / 200.0,  # Normalize
        features.get("key", 5) / 11.0,  # Normalize
        features.get("mode", 0.5)
    ]
    audio_features_matrix.append(audio_vec)
    song_to_artists[song["song_id"]] = song.get("artist_ids", [])[0] if song.get("artist_ids") else None

audio_features_matrix = torch.tensor(audio_features_matrix, dtype=torch.float32)

# Separate positive interactions (liked/played) from negatives (skipped/disliked)
positive_interactions = []
negative_interactions = []

for interaction in interactions:
    sid = interaction["song_id"]
    if sid not in song_to_idx:
        continue
    
    if interaction.get("liked") or (not interaction.get("skipped") and not interaction.get("disliked")):
        positive_interactions.append(song_to_idx[sid])
    elif interaction.get("skipped") or interaction.get("disliked"):
        negative_interactions.append(song_to_idx[sid])

print(f"Positive interactions: {len(positive_interactions)}, Negative: {len(negative_interactions)}")

# Hybrid Neural Collaborative Filtering Model
class HybridRecommender(nn.Module):
    def __init__(self, n_songs, n_artists, audio_dim=11, embed_dim=128, hidden_dim=256):
        super().__init__()
        # User embedding (long-term preference)
        self.user_embedding = nn.Embedding(1, embed_dim)
        
        # Song embeddings (collaborative)
        self.song_embedding = nn.Embedding(n_songs, embed_dim)
        
        # Artist embeddings
        self.artist_embedding = nn.Embedding(n_artists, embed_dim) if n_artists > 0 else None
        
        # Audio feature projection
        self.audio_projection = nn.Sequential(
            nn.Linear(audio_dim, 64),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(64, embed_dim)
        )
        
        # Deep layers for score computation
        input_size = embed_dim * 3  # user + song + audio
        if n_artists > 0:
            input_size += embed_dim  # + artist
            
        self.score_network = nn.Sequential(
            nn.Linear(input_size, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim // 2, 1),
            nn.Sigmoid()
        )
    
    def forward(self, song_idx, artist_idx, audio_features, return_embeddings=False):
        # Get embeddings
        user_emb = self.user_embedding(torch.tensor([0]))
        song_emb = self.song_embedding(song_idx)
        audio_emb = self.audio_projection(audio_features)
        
        # Combine embeddings
        combined = [user_emb.expand(song_emb.size(0), -1), song_emb, audio_emb]
        
        if self.artist_embedding is not None and artist_idx is not None:
            artist_emb = self.artist_embedding(artist_idx)
            combined.append(artist_emb)
        
        combined_emb = torch.cat(combined, dim=1)
        
        if return_embeddings:
            return self.score_network(combined_emb), song_emb, audio_emb
        
        return self.score_network(combined_emb)

def train(epochs=50, embed_dim=128, hidden_dim=256, lr=0.001, batch_size=32):
    if len(song_ids) == 0:
        print("No songs found in data/phase1_output.json — run phase1 first.")
        return
    
    print(f"Training hybrid model with {len(song_ids)} songs, {len(artist_ids)} artists, {len(genre_list)} genres")
    print(f"Embedding dim: {embed_dim}, Hidden dim: {hidden_dim}")
    
    model = HybridRecommender(
        n_songs=len(song_ids),
        n_artists=len(artist_ids),
        audio_dim=11,
        embed_dim=embed_dim,
        hidden_dim=hidden_dim
    )
    
    optimizer = optim.Adam(model.parameters(), lr=lr, weight_decay=1e-5)
    
    for epoch in range(epochs):
        model.train()
        random.shuffle(positive_interactions)
        
        total_loss = 0.0
        num_batches = 0
        
        for i in range(0, len(positive_interactions), batch_size):
            batch_pos = positive_interactions[i:i+batch_size]
            
            # Sample negatives (either from negative interactions or random)
            batch_neg = []
            for _ in range(len(batch_pos)):
                if negative_interactions and random.random() < 0.3:
                    # 30% chance to use actual negative
                    batch_neg.append(random.choice(negative_interactions))
                else:
                    # Random negative sampling
                    neg_idx = random.randint(0, len(song_ids) - 1)
                    batch_neg.append(neg_idx)
            
            # Prepare batch data
            pos_idx = torch.tensor(batch_pos, dtype=torch.long)
            neg_idx = torch.tensor(batch_neg, dtype=torch.long)
            
            pos_audio = audio_features_matrix[pos_idx]
            neg_audio = audio_features_matrix[neg_idx]
            
            # Get artist indices
            pos_artists = [artist_to_idx.get(song_to_artists.get(song_ids[idx])) 
                          for idx in batch_pos]
            neg_artists = [artist_to_idx.get(song_to_artists.get(song_ids[idx])) 
                          for idx in batch_neg]
            
            pos_artist_idx = torch.tensor([a if a is not None else 0 for a in pos_artists], dtype=torch.long)
            neg_artist_idx = torch.tensor([a if a is not None else 0 for a in neg_artists], dtype=torch.long)
            
            optimizer.zero_grad()
            
            # Forward pass
            pos_score = model(pos_idx, pos_artist_idx, pos_audio)
            neg_score = model(neg_idx, neg_artist_idx, neg_audio)
            
            # BPR loss: maximize difference between positive and negative scores
            loss = -torch.log(torch.sigmoid(pos_score - neg_score) + 1e-10).mean()
            
            # Add regularization to prevent overfitting
            reg_loss = 0.01 * (model.song_embedding.weight.norm(2) + model.user_embedding.weight.norm(2))
            total = loss + reg_loss
            
            total.backward()
            optimizer.step()
            
            total_loss += total.item()
            num_batches += 1
        
        avg_loss = total_loss / max(num_batches, 1)
        print(f"Epoch {epoch+1}/{epochs}, Loss: {avg_loss:.4f}")
    
    # Save enhanced model
    os.makedirs("models", exist_ok=True)
    
    model.eval()
    with torch.no_grad():
        # Extract final embeddings
        all_song_idx = torch.arange(len(song_ids))
        all_audio = audio_features_matrix
        all_artists = []
        for sid in song_ids:
            artist_id = song_to_artists.get(sid)
            artist_idx = artist_to_idx.get(artist_id) if artist_id else 0
            all_artists.append(artist_idx)
        all_artist_idx = torch.tensor(all_artists, dtype=torch.long)
        
        _, song_embeddings, audio_embeddings = model(all_song_idx, all_artist_idx, all_audio, return_embeddings=True)
    
    with open("models/embeddings.pkl", "wb") as f:
        pickle.dump({
            "user_embedding": model.user_embedding.weight.detach().numpy(),
            "song_embeddings": song_embeddings.detach().numpy(),
            "audio_embeddings": audio_embeddings.detach().numpy(),
            "audio_features_matrix": audio_features_matrix.numpy(),
            "song_to_idx": song_to_idx,
            "artist_to_idx": artist_to_idx,
            "genre_to_idx": genre_to_idx,
            "song_to_artists": song_to_artists,
            "embed_dim": embed_dim
        }, f)
    
    # Save full model for future fine-tuning
    torch.save({
        'model_state_dict': model.state_dict(),
        'optimizer_state_dict': optimizer.state_dict(),
        'hyperparameters': {
            'embed_dim': embed_dim,
            'hidden_dim': hidden_dim,
            'n_songs': len(song_ids),
            'n_artists': len(artist_ids)
        }
    }, "models/full_model.pth")
    
    print(f"✓ Phase 3 completed: Hybrid model trained with {embed_dim}D embeddings")
    print(f"✓ Model saved to models/ directory")

if __name__ == "__main__":
    train()
