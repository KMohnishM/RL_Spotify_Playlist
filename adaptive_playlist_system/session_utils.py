"""
Session Utilities: Skip Detection and Feedback Management

Provides utilities for:
- Skip detection based on play duration
- Session boundary detection  
- Feedback state management
- Interaction logging
"""

import json
import time
from datetime import datetime, timezone
from collections import defaultdict


class SessionTracker:
    def __init__(self, skip_threshold=0.3, session_gap_minutes=30):
        """
        Args:
            skip_threshold: Fraction of song that must be played to not count as skip (default 30%)
            session_gap_minutes: Minutes of inactivity before starting new session
        """
        self.skip_threshold = skip_threshold
        self.session_gap_seconds = session_gap_minutes * 60
        self.active_sessions = {}
        self.session_history = []
        
    def detect_skip(self, duration_ms, played_ms):
        """
        Determine if a song was skipped based on play duration.
        Spotify API Note: You can monitor progress_ms from current_playback endpoint.
        
        Returns:
            bool: True if skipped, False if completed
        """
        if duration_ms == 0:
            return False
        
        play_ratio = played_ms / duration_ms
        return play_ratio < self.skip_threshold
    
    def log_interaction(self, user_id, song_id, played_ms, duration_ms, 
                       liked=None, disliked=None, timestamp=None):
        """
        Log a song interaction with skip detection.
        
        Returns:
            dict: Interaction record with skip detection
        """
        if timestamp is None:
            timestamp = datetime.now(timezone.utc).isoformat()
        
        skipped = self.detect_skip(duration_ms, played_ms)
        
        interaction = {
            "user_id": user_id,
            "song_id": song_id,
            "timestamp": timestamp,
            "played_ms": played_ms,
            "duration_ms": duration_ms,
            "skipped": skipped,
            "skip_ratio": played_ms / max(duration_ms, 1),
            "liked": liked,
            "disliked": disliked
        }
        
        return interaction
    
    def detect_session_boundary(self, user_id, current_time):
        """
        Check if enough time has passed to start a new session.
        
        Returns:
            str: Session ID (new or existing)
        """
        if user_id not in self.active_sessions:
            # Start new session
            session_id = f"{user_id}_{int(time.time())}"
            self.active_sessions[user_id] = {
                "session_id": session_id,
                "start_time": current_time,
                "last_activity": current_time,
                "interactions": []
            }
            return session_id
        
        session = self.active_sessions[user_id]
        
        # Calculate time gap
        if isinstance(session["last_activity"], str):
            from dateutil import parser
            last_activity = parser.parse(session["last_activity"])
        else:
            last_activity = session["last_activity"]
            
        if isinstance(current_time, str):
            from dateutil import parser
            current_time = parser.parse(current_time)
            
        time_gap = (current_time - last_activity).total_seconds()
        
        if time_gap > self.session_gap_seconds:
            # Close old session and start new one
            self.session_history.append(session)
            session_id = f"{user_id}_{int(time.time())}"
            self.active_sessions[user_id] = {
                "session_id": session_id,
                "start_time": current_time,
                "last_activity": current_time,
                "interactions": []
            }
            return session_id
        else:
            # Continue existing session
            session["last_activity"] = current_time
            return session["session_id"]
    
    def add_to_session(self, user_id, interaction):
        """Add interaction to active session."""
        if user_id in self.active_sessions:
            self.active_sessions[user_id]["interactions"].append(interaction)
    
    def get_session_stats(self, user_id):
        """Get statistics for current session."""
        if user_id not in self.active_sessions:
            return None
        
        session = self.active_sessions[user_id]
        interactions = session["interactions"]
        
        if not interactions:
            return None
        
        total = len(interactions)
        skipped = sum(1 for i in interactions if i.get("skipped"))
        liked = sum(1 for i in interactions if i.get("liked"))
        disliked = sum(1 for i in interactions if i.get("disliked"))
        
        return {
            "session_id": session["session_id"],
            "total_songs": total,
            "skipped_count": skipped,
            "skip_rate": skipped / total if total > 0 else 0,
            "liked_count": liked,
            "disliked_count": disliked,
            "engagement_score": (total - skipped + liked * 2 - disliked * 2) / max(total, 1)
        }
    
    def get_recent_songs(self, user_id, n=10):
        """Get N most recent songs from active session."""
        if user_id not in self.active_sessions:
            return []
        
        interactions = self.active_sessions[user_id]["interactions"]
        recent = interactions[-n:] if len(interactions) > n else interactions
        return [i["song_id"] for i in recent]


# Global session tracker instance
_tracker = SessionTracker()

def get_session_tracker():
    """Get the global session tracker instance."""
    return _tracker


if __name__ == "__main__":
    print("Session utilities module loaded.")
    print("Key features:")
    print("- Skip detection (< 30% played = skip)")
    print("- Session boundary detection (30min inactivity)")
    print("- Feedback management (like/dislike/skip)")
    print("- Compatible with Spotify Web API playback monitoring")
