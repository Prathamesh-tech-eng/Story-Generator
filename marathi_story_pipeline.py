# marathi_story_pipeline.py

from typing import Dict, Any, List, Optional

# Lightweight ISO 8601 duration parser (supports formats like PT1H2M3S).
# We avoid the external 'isodate' dependency by parsing manually.
import re
from datetime import timedelta

from youtube_fetcher import YouTubeTranscriptFetcher
from transcript_cleaner import TranscriptCleaner
from story_prompt_builder import StoryPromptBuilder


class MarathiStoryPipeline:
    """
    High-level pipeline:
    1. Fetch trending Marathi story videos and transcripts
    2. Clean each transcript
    3. Build story-generation prompts for LLM
    """

    def __init__(self, youtube_api_key: str):
        self.fetcher = YouTubeTranscriptFetcher(youtube_api_key)
        # initialize transcript cleaner and prompt builder instances
        self.cleaner = TranscriptCleaner()
        self.prompt_builder = StoryPromptBuilder()
    def _duration_to_minutes(self, duration_str: str) -> int:
        """
        Convert YouTube ISO 8601 duration (e.g. 'PT15M30S') to whole minutes.
        Fallback to 15 minutes if missing or invalid.
        """
        if not duration_str:
            return 15
        try:
            # Parse ISO 8601 durations like "PT1H2M3S" or "P1DT2H"
            pattern = re.compile(
                r'^P'                                   # starts with 'P'
                r'(?:(?P<days>\d+)D)?'                  # days
                r'(?:T'                                 # time part begins with 'T'
                r'(?:(?P<hours>\d+)H)?'                 # hours
                r'(?:(?P<minutes>\d+)M)?'               # minutes
                r'(?:(?P<seconds>\d+)S)?'               # seconds
                r')?$'
            )
            m = pattern.match(duration_str)
            if not m:
                return 15
            parts = {k: int(v) if v else 0 for k, v in m.groupdict().items()}
            td = timedelta(
                days=parts.get("days", 0),
                hours=parts.get("hours", 0),
                minutes=parts.get("minutes", 0),
                seconds=parts.get("seconds", 0),
            )
            minutes = int(round(td.total_seconds() / 60.0))
            return max(1, minutes)
        except Exception:
            return 15
        

    def process_trending_videos(
        self,
        max_videos: int = 5,
        default_target_duration: Optional[int] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Main entrypoint.

        Returns:
          {
            video_id: {
              "title": str,
              "channel": str,
              "raw_transcript": str,
              "cleaned_transcript": str,
              "target_duration": int,
              "story_prompt": str,
              "view_count": int,
            },
            ...
          }
        """

        # 1. Fetch raw transcripts with metadata using your existing fetcher
        raw_results = self.fetcher.fetch_all_transcripts(max_videos=max_videos)

        pipeline_output: Dict[str, Dict[str, Any]] = {}

        for vid_id, info in raw_results.items():
            raw_transcript = info["transcript"]
            title = info["title"]
            channel = info["channel"]
            view_count = info.get("view_count", 0)

            # If your fetcher stored duration, use it; else None
            # You might store duration in fetch_all_transcripts if needed.
            duration_str = info.get("duration", "")

            if default_target_duration is not None:
                target_duration = default_target_duration
            else:
                # Derive from YouTube duration if available
                target_duration = self._duration_to_minutes(duration_str) if duration_str else 15

            # 2. Clean transcript
            cleaned = self.cleaner.clean_transcript(raw_transcript)

            # 3. Build story prompt from cleaned transcript
            story_prompt = self.prompt_builder.build_trend_based_prompt(
                transcript=cleaned,
                target_duration=target_duration,
            )

            pipeline_output[vid_id] = {
                "title": title,
                "channel": channel,
                "raw_transcript": raw_transcript,
                "cleaned_transcript": cleaned,
                "target_duration": target_duration,
                "story_prompt": story_prompt,
                "view_count": view_count,
            }

        return pipeline_output


# ---------------- Example CLI usage ---------------- #

if __name__ == "__main__":
    API_KEY = "YOUR_YOUTUBE_DATA_API_KEY"

    if API_KEY == "YOUR_YOUTUBE_DATA_API_KEY":
        print("Please insert a valid YouTube Data API Key in the code.")
    else:
        pipeline = MarathiStoryPipeline(API_KEY)

        # Process top 3 videos and build prompts
        results = pipeline.process_trending_videos(max_videos=3)

        print(f"\nTotal videos processed: {len(results)}")

        for vid_id, data in results.items():
            print("\n" + "=" * 80)
            print(f"VIDEO ID: {vid_id}")
            print(f"TITLE   : {data['title']}")
            print(f"CHANNEL : {data['channel']}")
            print(f"VIEWS   : {data['view_count']}")
            print(f"TARGET DURATION: {data['target_duration']} minutes")
            print("-" * 80)
            print("CLEANED TRANSCRIPT (snippet):")
            print(data["cleaned_transcript"][:300] + "...")
            print("-" * 80)
            print("STORY GENERATION PROMPT (snippet):")
            print(data["story_prompt"][:500] + "...")
            print("=" * 80)
