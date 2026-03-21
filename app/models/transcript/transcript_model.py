"""
Transcript Data Model

Speech-to-text transcription records with timestamps and search functionality.
"""

import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import List


@dataclass
class Segment:
    """Text segment with timestamp for subtitle/speech alignment."""
    start: float  # Start time in seconds
    end: float    # End time in seconds
    text: str     # Transcript text content


@dataclass
class Transcript:
    """Transcription record model for storing speech-to-text results."""

    transcript_id: str
    video_file_path: str
    audio_file_path: str
    transcription_text: str
    segments: List[Segment] = field(default_factory=list)
    model_used: str = "medium"
    language: str = "zh"
    duration: float = 0.0
    created_at: str = ""
    file_size: int = 0

    def render_timestamped_text(self) -> str:
        """Render transcript text with timestamps when segments are available."""
        if self.segments:
            lines = []
            for segment in self.segments:
                start_str = self._format_duration(segment.start)
                end_str = self._format_duration(segment.end)
                lines.append(f"[{start_str} - {end_str}] {segment.text.strip()}")
            return "\n".join(lines)
        return self.transcription_text

    def find_matching_segments(self, query: str) -> List[Segment]:
        """Return transcript segments matching the query."""
        query = (query or "").strip().lower()
        if not query or not self.segments:
            return []
        return [
            segment for segment in self.segments
            if query in segment.text.lower()
        ]

    @staticmethod
    def _format_duration(seconds: float) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "transcript_id": self.transcript_id,
            "video_file_path": self.video_file_path,
            "audio_file_path": self.audio_file_path,
            "transcription_text": self.transcription_text,
            "segments": [
                {"start": s.start, "end": s.end, "text": s.text}
                for s in self.segments
            ],
            "model_used": self.model_used,
            "language": self.language,
            "duration": self.duration,
            "created_at": self.created_at,
            "file_size": self.file_size
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Transcript':
        """Create Transcript from dictionary."""
        return cls(
            transcript_id=data["transcript_id"],
            video_file_path=data["video_file_path"],
            audio_file_path=data["audio_file_path"],
            transcription_text=data.get("transcription_text", ""),
            segments=[
                Segment(**s) for s in data.get("segments", [])
            ],
            model_used=data.get("model_used", "medium"),
            language=data.get("language", "zh"),
            duration=data.get("duration", 0.0),
            created_at=data.get("created_at", ""),
            file_size=data.get("file_size", 0)
        )


class TranscriptManager:
    """Manager for transcript records with search functionality."""

    def __init__(self, config_dir: str):
        """
        Initialize transcript manager.

        Args:
            config_dir: Configuration directory path
        """
        self.config_file = os.path.join(config_dir, "transcripts.json")
        self.transcripts: List[Transcript] = []
        self.load()

    def load(self):
        """Load transcripts from JSON file."""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.transcripts = [
                        Transcript.from_dict(t) for t in data
                    ]
            except Exception as e:
                print(f"Error loading transcripts: {e}")
                self.transcripts = []

    def save(self):
        """Save transcripts to JSON file."""
        try:
            data = [t.to_dict() for t in self.transcripts]
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving transcripts: {e}")

    def add(self, transcript: Transcript):
        """
        Add a new transcript record.

        Args:
            transcript: Transcript object to add
        """
        self.transcripts.append(transcript)
        self.save()

    def search(self, query: str) -> List[Transcript]:
        """
        Search transcripts by filename or content.

        Args:
            query: Search query string

        Returns:
            List of matching transcripts
        """
        if not query.strip():
            return self.transcripts.copy()

        query_lower = query.lower()
        results = []

        for t in self.transcripts:
            rendered_text = t.render_timestamped_text().lower()
            # Search in filename
            if query_lower in os.path.basename(t.video_file_path).lower():
                results.append(t)
            elif query_lower in os.path.basename(t.audio_file_path).lower():
                results.append(t)
            # Search in transcription text
            elif query_lower in t.transcription_text.lower():
                results.append(t)
            elif query_lower in rendered_text:
                results.append(t)

        return results

    def delete(self, transcript_id: str) -> bool:
        """
        Delete a transcript by ID.

        Args:
            transcript_id: ID of transcript to delete

        Returns:
            True if deleted, False if not found
        """
        initial_count = len(self.transcripts)
        self.transcripts = [
            t for t in self.transcripts
            if t.transcript_id != transcript_id
        ]

        if len(self.transcripts) < initial_count:
            self.save()
            return True
        return False

    def get_by_id(self, transcript_id: str) -> Transcript | None:
        """
        Get transcript by ID.

        Args:
            transcript_id: ID of transcript

        Returns:
            Transcript object or None if not found
        """
        for t in self.transcripts:
            if t.transcript_id == transcript_id:
                return t
        return None
