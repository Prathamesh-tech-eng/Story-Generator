import logging
from dotenv import load_dotenv
import os

from youtube_fetcher import YouTubeTranscriptFetcher  # your class

logging.basicConfig(level=logging.INFO)

load_dotenv()
api_key = os.getenv("YOUTUBE_API_KEY")

if not api_key:
    print("YOUTUBE_API_KEY not set in .env")
    exit(1)

fetcher = YouTubeTranscriptFetcher(api_key)

print("Getting trending Marathi videos...")
videos = fetcher.get_trending_marathi_videos()
print(f"Videos found: {len(videos)}")
for v in videos:
    print("-", v["id"], v["title"])

print("\nFetching transcripts...")
results = fetcher.fetch_all_transcripts(max_videos=5)
print(f"Transcripts fetched: {len(results)}")
for vid, info in results.items():
    print(f"\n=== {info['title']} ===")
    print("Words:", info["word_count"])
    print("Snippet:", info["transcript"][:200], "...")
