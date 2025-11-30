import os
import time
import logging
from typing import Dict, Any, Optional

import yaml


from youtube_fetcher import YouTubeTranscriptFetcher
from transcript_cleaner import TranscriptCleaner
from story_prompt_builder import StoryPromptBuilder
from grammar_corrector import GrammarCorrector
from custom_story_generator import CustomStoryGenerator

try:
    import importlib

    _openai_mod = importlib.import_module("openai")
    OpenAI = getattr(_openai_mod, "OpenAI", None)
except Exception:
    OpenAI = None

from dotenv import load_dotenv
load_dotenv()  # This will load .env into environment variables

# ----------------- Logging Setup -----------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger("MarathiStoryApp")


# ----------------- Config Loader -----------------


def _expand_env_vars(obj: Any) -> Any:
    """
    Recursively expand ${VAR_NAME} in strings using environment variables.
    """
    if isinstance(obj, dict):
        return {k: _expand_env_vars(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_expand_env_vars(v) for v in obj]
    elif isinstance(obj, str):
        # Simple ${VAR} replacement
        if obj.startswith("${") and obj.endswith("}"):
            var_name = obj[2:-1]
            val = os.getenv(var_name)
            if val is None:
                raise ValueError(f"Environment variable {var_name} is not set.")
            return val
        return obj
    else:
        return obj


def load_config(path: str) -> Dict[str, Any]:
    """
    Load YAML config and expand environment variable placeholders.
    """
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    cfg = _expand_env_vars(cfg)
    return cfg


# ----------------- Main Orchestrator -----------------


class MarathiStoryApp:
    def __init__(self, config: Dict[str, Any]):
        """
        config structure expected:

        api:
          openai_key: ${OPENAI_API_KEY}
          youtube_key: ${YOUTUBE_API_KEY}

        generation:
          default_duration: 15
          fallback_model: "gpt-3.5-turbo"
          max_retries: 3

        ui:
          theme: "light"
          language: "marathi"
        """
        self.config = config

        api_cfg = config.get("api", {})
        gen_cfg = config.get("generation", {})

        self.openai_key: str = api_cfg.get("openai_key", "")
        self.youtube_key: str = api_cfg.get("youtube_key", "")

        if not self.openai_key:
            logger.warning("OpenAI API key is missing in config.")
        if not self.youtube_key:
            logger.warning("YouTube API key is missing in config.")

        self.default_duration: int = gen_cfg.get("default_duration", 15)
        self.fallback_model: str = gen_cfg.get("fallback_model", "gpt-3.5-turbo")
        self.max_retries: int = gen_cfg.get("max_retries", 3)

        # You can optionally set a primary model here
        self.primary_model: str = gen_cfg.get("primary_model", "gpt-4.1-mini")

        # --- Initialize components ---
        self.transcript_fetcher = YouTubeTranscriptFetcher(self.youtube_key)
        self.cleaner = TranscriptCleaner()
        self.prompt_builder = StoryPromptBuilder()
        self.grammar_corrector = GrammarCorrector(
            api_key=self.openai_key,
            model=self.primary_model,
            max_retries=self.max_retries,
        )
        self.custom_generator = CustomStoryGenerator(
            api_key=self.openai_key,
            prompt_builder=self.prompt_builder,
            model=self.primary_model,
            max_retries=self.max_retries,
        )

        # Shared OpenAI client for direct story generation calls
        if OpenAI is not None and self.openai_key:
            self._client = OpenAI(api_key=self.openai_key)
        else:
            self._client = None
            logger.warning(
                "OpenAI client not initialized. _call_ai_api will fail if used."
            )

    # ----------------- Trend-based Pipeline -----------------

    def generate_from_trends(self) -> Dict[str, Any]:
        """
        Complete trend-based generation pipeline:
        1. Fetch trending Marathi transcripts
        2. Clean transcript
        3. Build story-generation prompt
        4. Generate raw story via AI
        5. Apply grammar correction
        6. Return result + metrics

        Returns dict:
        {
          'success': bool,
          'trend_source': str,
          'generated_story': str,
          'raw_story': str,
          'metrics': { ... },
          'error': Optional[str],
        }
        """
        start_total = time.perf_counter()
        metrics: Dict[str, float] = {}

        try:
            # Step 1: Fetch transcripts
            t0 = time.perf_counter()
            transcripts = self.transcript_fetcher.fetch_all_transcripts()
            metrics["fetch_seconds"] = time.perf_counter() - t0

            if not transcripts:
                raise RuntimeError("No transcripts found from trending videos.")

            # For simplicity, use first transcript
            first_key = list(transcripts.keys())[0]
            first_item = transcripts[first_key]
            title = first_item.get("title", "Unknown Title")
            channel_name = first_item.get("channel", "Unknown Channel")
            view_count = first_item.get("view_count", 0)
            raw_transcript = first_item.get("transcript", "")

            # Step 2: Clean transcript
            t1 = time.perf_counter()
            cleaned = self.cleaner.clean_transcript(raw_transcript)
            metrics["clean_seconds"] = time.perf_counter() - t1

            # Step 3: Build story prompt
            t2 = time.perf_counter()
            prompt = self.prompt_builder.build_trend_based_prompt(
                transcript=cleaned,
                target_duration=self.default_duration,
            )
            metrics["prompt_build_seconds"] = time.perf_counter() - t2

            # Step 4: Generate raw story
            t3 = time.perf_counter()
            raw_story = self._call_ai_api(prompt)
            metrics["generation_seconds"] = time.perf_counter() - t3

            if not raw_story:
                raise RuntimeError("Raw story generation returned empty text.")

            # Step 5: Grammar correction
            t4 = time.perf_counter()
            final_story = self.grammar_corrector.correct_marathi_grammar(raw_story)
            metrics["grammar_seconds"] = time.perf_counter() - t4

            metrics["total_seconds"] = time.perf_counter() - start_total

            logger.info(
                "Trend-based pipeline completed in %.2f seconds",
                metrics["total_seconds"],
            )

            return {
                "success": True,
                "trend_source": title,
                "trend_video_id": first_key,
                "video_meta": {
                    "channel": channel_name,
                    "view_count": view_count,
                },
                "generated_story": final_story,
                "raw_story": raw_story,
                "cleaned_transcript": cleaned,
                "metrics": metrics,
                "error": None,
            }

        except Exception as e:
            metrics["total_seconds"] = time.perf_counter() - start_total
            logger.error(f"Trend-based pipeline failed: {e}", exc_info=True)
            return {
                "success": False,
                "trend_source": None,
                "trend_video_id": None,
                "video_meta": {},
                "generated_story": "",
                "raw_story": "",
                "cleaned_transcript": "",
                "metrics": metrics,
                "error": str(e),
            }

    # ----------------- Custom Story Pipeline -----------------

    def generate_custom_story(self, user_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Custom story generation pipeline using CustomStoryGenerator.

        user_input expected structure:
        {
            "basic_idea": str,
            "genre": "comedy|horror|spiritual|family|drama|romantic",
            "writing_style": str,  # curated style key referencing famous Marathi literature
            "word_count": int,
            "parts": int,
            "characters": [str, ...],
            "include_real_world": bool,
            "twists": int,
            "reference_transcript": Optional[str],
            "historical_context": Optional[str],
        }

        Returns dict:
        {
          'success': bool,
          'parts': { 'part_1': str, ... },
          'metrics': { ... },
          'error': Optional[str],
        }
        """
        start_total = time.perf_counter()
        metrics: Dict[str, float] = {}

        try:
            t0 = time.perf_counter()
            parts_dict = self.custom_generator.generate_custom_story(user_input)
            metrics["generation_seconds"] = time.perf_counter() - t0

            # Per-part grammar correction (optional but nice)
            t1 = time.perf_counter()
            corrected_parts: Dict[str, str] = {}
            for part_key, text in parts_dict.items():
                corrected_parts[part_key] = self.grammar_corrector.correct_marathi_grammar(
                    text
                )
            metrics["grammar_seconds"] = time.perf_counter() - t1

            metrics["total_seconds"] = time.perf_counter() - start_total
            logger.info(
                "Custom story pipeline completed in %.2f seconds",
                metrics["total_seconds"],
            )

            return {
                "success": True,
                "parts_raw": parts_dict,
                "parts_corrected": corrected_parts,
                "metrics": metrics,
                "error": None,
            }

        except Exception as e:
            metrics["total_seconds"] = time.perf_counter() - start_total
            logger.error(f"Custom story pipeline failed: {e}", exc_info=True)
            return {
                "success": False,
                "parts_raw": {},
                "parts_corrected": {},
                "metrics": metrics,
                "error": str(e),
            }

    # ----------------- Internal OpenAI Call -----------------

    def _call_ai_api(self, prompt: str, max_retries: Optional[int] = None) -> str:
        """
        Low-level wrapper for a single-shot story generation call.

        - Uses primary_model by default
        - On repeated failures, can switch to fallback_model
        - Logs performance and errors
        """
        if self._client is None:
            logger.error("OpenAI client not available. Returning empty string.")
            return ""

        retries = max_retries if max_retries is not None else self.max_retries
        model = self.primary_model
        switched_to_fallback = False
        last_error: Optional[Exception] = None

        for attempt in range(1, retries + 1):
            try:
                t0 = time.perf_counter()
                response = self._client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are an expert Marathi storyteller. "
                                "You write only Marathi story text, no explanations."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.7,
                )
                elapsed = time.perf_counter() - t0
                logger.info(
                    "AI call succeeded with model %s in %.2f seconds (attempt %d/%d)",
                    model,
                    elapsed,
                    attempt,
                    retries,
                )

                if response and response.choices:
                    return response.choices[0].message.content.strip()

                raise RuntimeError("Empty response or no choices from AI API.")

            except Exception as e:
                last_error = e
                logger.error(
                    "AI call failed with model %s on attempt %d/%d: %s",
                    model,
                    attempt,
                    retries,
                    e,
                )

                # If not yet using fallback and we have one, switch to fallback
                if (
                    not switched_to_fallback
                    and self.fallback_model
                    and self.fallback_model != model
                ):
                    logger.warning(
                        "Switching to fallback model: %s", self.fallback_model
                    )
                    model = self.fallback_model
                    switched_to_fallback = True
                time.sleep(1.0 * attempt)

        logger.error("AI call failed after %d attempts: %s", retries, last_error)
        return ""


# ----------------- Example CLI Usage -----------------

if __name__ == "__main__":
    """
    Example usage:

    1. Create a config.yaml like:

       api:
         openai_key: ${OPENAI_API_KEY}
         youtube_key: ${YOUTUBE_API_KEY}

       generation:
         default_duration: 15
         fallback_model: "gpt-3.5-turbo"
         max_retries: 3

       ui:
         theme: "light"
         language: "marathi"

    2. Export OPENAI_API_KEY and YOUTUBE_API_KEY in your environment.

    3. Run: python marathi_story_app.py
    """

    try:
        cfg = load_config("config.yaml")
        app = MarathiStoryApp(cfg)

        # Quick demo: trend-based
        trend_result = app.generate_from_trends()
        if trend_result["success"]:
            print("\n=== TREND-BASED STORY ===\n")
            print("Source Title:", trend_result["trend_source"])
            print("\n--- Final Story (snippet) ---\n")
            print(trend_result["generated_story"][:800] + "...")
        else:
            print("Trend-based generation failed:", trend_result["error"])

        # Quick demo: custom story
        user_input_demo = {
            "basic_idea": "एका गावातील मुलाचा स्वप्नांचा संघर्ष आणि त्याचा विजय",
            "genre": "family",
            "writing_style": "emotional",
            "word_count": 1500,
            "parts": 3,
            "characters": ["सागर", "आई", "आजोबा", "मित्र रोहन"],
            "include_real_world": True,
        }

        custom_result = app.generate_custom_story(user_input_demo)
        if custom_result["success"]:
            print("\n=== CUSTOM STORY (CORRECTED PARTS) ===\n")
            for part_key, text in custom_result["parts_corrected"].items():
                print(f"\n--- {part_key.upper()} (snippet) ---\n")
                print(text[:500] + "...")
        else:
            print("Custom story generation failed:", custom_result["error"])

    except Exception as e:
        logger.error(f"Fatal error in main application: {e}", exc_info=True)
