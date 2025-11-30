import time
import random
import logging
from typing import List, Dict, Optional, Any

import re
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from youtube_transcript_api import (
    YouTubeTranscriptApi,
    TranscriptsDisabled,
    NoTranscriptFound,
)

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class YouTubeTranscriptFetcher:
    def __init__(self, youtube_api_key: str):
        """
        Initialize the fetcher with YouTube Data API key.
        """
        self.youtube_api_key = youtube_api_key
        self.youtube = build("youtube", "v3", developerKey=self.youtube_api_key)

        # Keywords to identify "story" content in Marathi/English
        self.story_keywords: List[str] = [
            "goshti",
            "katha",
            "story",
            "kahani",
            "bodhkatha",
            "pauranik",
            "motivational story",
            "marathi inspiration",
        ]

    def _exponential_backoff(self, func, *args, **kwargs) -> Any:
        """
        Helper method to handle rate limiting with exponential backoff.
        """
        max_retries = 5
        base_delay = 1

        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except HttpError as e:
                status = getattr(e.resp, "status", None)
                if status in [403, 429]:
                    # Most common for quota / rate limit
                    sleep_time = (base_delay * (2 ** attempt)) + random.uniform(0, 1)
                    logger.warning(
                        f"Rate/Quota limit hit (HTTP {status}). Retrying in {sleep_time:.2f}s..."
                    )
                    time.sleep(sleep_time)
                else:
                    logger.error(f"Non-retryable HttpError (HTTP {status}): {e}")
                    raise
            except Exception as e:
                logger.error(f"Unexpected error in API call: {e}")
                raise
        return None

    def _is_likely_marathi(self, text: str) -> bool:
        """
        Marathi language detection using heuristics:
        - Presence of Devanagari characters
        - Presence of Marathi content-related keywords
        """
        if not isinstance(text, str):
            return False

        text_lower = text.lower()

        marathi_content_indicators = [
            "गोष्ट",
            "कथा",
            "कहाणी",
            "बोधकथा",
            "पौराणिक",
            "श्यामची आई",
            "नैतिक",
            "मराठी",
            "महाराष्ट्र",
            "ग्रामीण",
            "फॅमिली",
            "कुटुंब",
        ]

        # Check for any Devanagari character (covers Marathi, Hindi, etc.)
        has_devanagari = any("\u0900" <= ch <= "\u097F" for ch in text)

        # Check for Marathi-specific terms (in lowercased text where applicable)
        has_marathi_content = any(indicator in text_lower for indicator in marathi_content_indicators)

        return bool(has_devanagari or has_marathi_content)

    def _parse_iso8601_duration(self, duration_str: str) -> Optional[float]:
        """
        Minimal ISO8601 duration parser that returns total seconds for strings like:
        PT1H30M10S, PT15M, P1DT2H, etc. Returns None if it cannot parse.
        """
        if not isinstance(duration_str, str) or not duration_str:
            return None

        # Accept patterns like PnDTnHnMnS and partial variants
        pattern = r'^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$'
        match = re.match(pattern, duration_str)
        if not match:
            return None

        days = int(match.group("days") or 0)
        hours = int(match.group("hours") or 0)
        minutes = int(match.group("minutes") or 0)
        seconds = int(match.group("seconds") or 0)

        total_seconds = days * 86400 + hours * 3600 + minutes * 60 + seconds
        return float(total_seconds)

    def _is_appropriate_duration(self, duration_str: str) -> bool:
        """
        Filter videos by duration - ideal for stories are 5-30 minutes.
        YouTube duration format: PT1H30M10S (ISO 8601).
        Uses a local parser to avoid an external dependency.
        """
        if not duration_str:
            # If missing, we won't discard it aggressively
            return True
        try:
            seconds = self._parse_iso8601_duration(duration_str)
            if seconds is None:
                # If parsing fails, keep the video rather than over-filtering
                return True
            minutes = seconds / 60
            return 5 <= minutes <= 30
        except Exception:
            # If parsing fails unexpectedly, keep the video rather than over-filtering
            return True

    def _get_video_details(self, video_id: str) -> Optional[Dict[str, Any]]:
        """
        Get additional video details like duration and view count.
        """
        try:
            request = self.youtube.videos().list(
                part="contentDetails,statistics",
                id=video_id,
            )
            response = self._exponential_backoff(request.execute)

            if response and response.get("items"):
                item = response["items"][0]
                # viewCount comes as string, convert to int safely
                raw_view_count = item["statistics"].get("viewCount", "0")
                try:
                    view_count = int(raw_view_count)
                except ValueError:
                    view_count = 0

                return {
                    "viewCount": view_count,
                    "duration": item["contentDetails"].get("duration", ""),
                }
        except Exception as e:
            logger.error(f"Error getting video details for {video_id}: {e}")
        return None

    def get_trending_marathi_videos(self) -> List[Dict[str, Any]]:
        """
        Fetch popular Marathi story videos with language & content heuristics.
        """
        logger.info("Fetching Marathi story videos...")
        video_list: List[Dict[str, Any]] = []

        try:
            request = self.youtube.search().list(
                part="snippet",
                type="video",
                regionCode="IN",
                relevanceLanguage="mr",  # Marathi language preference
                maxResults=25,
                q="मराठी गोष्ट कथा",  # Search query for Marathi stories
                videoDuration="medium",  # 4–20 minute videos (roughly)
                order="viewCount",
            )

            response = self._exponential_backoff(request.execute)

            if not response:
                return []

            for item in response.get("items", []):
                snippet = item["snippet"]
                video_id = item["id"]["videoId"]

                # Get detailed video statistics + duration
                video_details = self._get_video_details(video_id)
                if not video_details:
                    continue

                # Duration filter (5–30 minutes ideally)
                if not self._is_appropriate_duration(video_details.get("duration", "")):
                    continue

                title = snippet["title"]
                description = snippet.get("description", "")

                title_lower = title.lower()
                desc_lower = description.lower()

                is_story = any(
                    kw in title_lower or kw in desc_lower for kw in self.story_keywords
                )

                is_marathi = self._is_likely_marathi(title + " " + description)

                if is_marathi and is_story:
                    video_list.append(
                        {
                            "id": video_id,
                            "title": title,
                            "channel": snippet["channelTitle"],
                            "view_count": video_details.get("viewCount", 0),
                            "duration": video_details.get("duration", ""),
                        }
                    )

                if len(video_list) >= 10:
                    break

        except Exception as e:
            logger.error(f"Error fetching video list: {e}")

        logger.info(f"Found {len(video_list)} relevant Marathi story videos.")
        return video_list

    def get_video_transcript(self, video_id: str) -> Optional[str]:
        """
        Fetch transcript using youtube-transcript-api v1.2.3 style API.
        Tries Marathi first, then Hindi, then English.
        """
        try:
            language_priority = ['mr', 'mr-IN', 'hi', 'en']

            ytt_api = YouTubeTranscriptApi()

            # Ask API to pick the best available language from our list
            fetched = ytt_api.fetch(video_id, languages=language_priority)

            # Convert to raw data: list of {text, start, duration}
            raw_snippets = fetched.to_raw_data()

            full_text = " ".join(
                snippet["text"].strip()
                for snippet in raw_snippets
                if snippet.get("text", "").strip()
            )

            # Basic quality check
            word_count = len(full_text.split())
            if word_count < 50:
                logger.warning(
                    f"Transcript too short ({word_count} words) for video {video_id}"
                )
                return None

            logger.info(
                f"Successfully fetched transcript for {video_id} "
                f"in language={fetched.language_code}"
            )
            return full_text

        except Exception as e:
            logger.warning(f"Error fetching transcript for {video_id}: {e}")
            return None

    def fetch_all_transcripts(self, max_videos: int = 3) -> Dict[str, Dict[str, Any]]:
        """
        Main pipeline: find Marathi story videos and fetch their transcripts.
        """
        results: Dict[str, Dict[str, Any]] = {}
        videos = self.get_trending_marathi_videos()

        if not videos:
            logger.warning("No Marathi story videos found.")
            return results

        logger.info(f"Processing {len(videos)} videos for transcripts...")

        successful = 0
        total = min(len(videos), max_videos)

        for i, video in enumerate(videos, 1):
            vid_id = video["id"]
            logger.info(
                f"({i}/{len(videos)}) Fetching transcript: {video['title'][:60]}..."
            )

            transcript_text = self.get_video_transcript(vid_id)

            if transcript_text:
                word_count = len(transcript_text.split())
                results[vid_id] = {
                    "title": video["title"],
                    "transcript": transcript_text,
                    "channel": video["channel"],
                    "view_count": video["view_count"],
                    "word_count": word_count,
                }
                successful += 1
                logger.info(f"✓ Success ({successful}/{max_videos})")
            else:
                logger.info("✗ Skipped (no transcript)")

            if i < len(videos):
                time.sleep(1.5)

            if successful >= max_videos:
                break

        logger.info(
            f"Pipeline complete: {successful} transcripts fetched successfully out of {total} target videos."
        )
        return results


# Example Usage
if __name__ == "__main__":
    # Replace with your actual API Key
    API_KEY = "YOUR_YOUTUBE_DATA_API_KEY"

    if API_KEY == "YOUR_YOUTUBE_DATA_API_KEY":
        print("Please insert a valid YouTube Data API Key in the code.")
    else:
        fetcher = YouTubeTranscriptFetcher(API_KEY)
        data = fetcher.fetch_all_transcripts(max_videos=3)

        print(f"\nTotal Transcripts Fetched: {len(data)}")
        for vid_id, info in data.items():
            print(f"\n--- {info['title']} ---")
            print(f"Channel: {info['channel']}")
            print(f"Views: {info['view_count']}")
            print(f"Words: {info['word_count']}")
            print(f"Transcript Snippet: {info['transcript'][:150]}...")
