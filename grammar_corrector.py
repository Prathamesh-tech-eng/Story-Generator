import logging
import time
from typing import Optional
import importlib

logger = logging.getLogger(__name__)

# Dynamically import OpenAI client if available
try:
    _openai_mod = importlib.import_module("openai")
    OpenAI = getattr(_openai_mod, "OpenAI", None)
except Exception:
    OpenAI = None


class GrammarCorrector:
    """
    Uses an AI model (e.g., OpenAI) to correct ONLY Marathi grammar, spelling,
    and punctuation — without altering story content, plot, or structure.
    """

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4.1-mini",
        max_retries: int = 3,
        retry_backoff: float = 1.5,
    ):
        """
        :param api_key: API key for OpenAI client.
        :param model:   Model name to use for grammar correction.
        :param max_retries: Number of retries on API failure.
        :param retry_backoff: Backoff factor for retries (seconds multiplier).
        """
        self.api_key = api_key
        self.model = model
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff

        if OpenAI is None:
            logger.warning(
                "openai package not installed. GrammarCorrector will "
                "fallback to returning original text."
            )
            self.client = None
        else:
            self.client = OpenAI(api_key=self.api_key)

        self.correction_prompt = (
            "CORRECT ONLY grammatical errors in this Marathi story without changing any content:\n\n"
            "{generated_story}\n\n"
            "STRICT INSTRUCTIONS:\n"
            "- Fix spelling, punctuation, and grammar only.\n"
            "- Preserve all names, places, story events exactly.\n"
            "- Maintain original paragraph structure and dialogue.\n"
            "- Keep Marathi idioms and cultural references unchanged.\n"
            "- Do not add, remove, or modify story content.\n"
            "- Output only the corrected text with no explanations.\n"
        )

    # ------------------ Public API ------------------ #

    def correct_marathi_grammar(self, story_text: str) -> str:
        """
        Correct grammar of Marathi story using AI, with:
        - Retry logic for API failures
        - Content-preservation validation
        - Fallback to original text if anything goes wrong
        """
        if not isinstance(story_text, str) or not story_text.strip():
            logger.warning("Empty or invalid story_text, returning as-is.")
            return story_text

        if self.client is None:
            logger.error("No AI client available. Returning original text.")
            return story_text

        prompt = self.correction_prompt.format(generated_story=story_text.strip())
        last_error: Optional[Exception] = None

        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are an expert Marathi language editor. "
                                "You only correct grammar, spelling, and punctuation, "
                                "without changing story content or structure."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.0,
                )

                corrected_text = (
                    response.choices[0].message.content.strip()
                    if response and response.choices
                    else ""
                )

                if not corrected_text:
                    raise RuntimeError("Empty response from grammar model.")

                # Validate that content hasn't been altered heavily
                if self.validate_correction(story_text, corrected_text):
                    return corrected_text
                else:
                    logger.warning(
                        "Validation failed: corrected text seems to alter content. "
                        "Falling back to original."
                    )
                    return story_text

            except Exception as e:
                last_error = e
                logger.error(
                    f"Grammar correction attempt {attempt + 1}/{self.max_retries} failed: {e}"
                )

                # Last attempt -> break
                if attempt == self.max_retries - 1:
                    break

                # Exponential backoff
                sleep_time = (self.retry_backoff ** attempt)
                time.sleep(sleep_time)

        logger.error(f"Grammar correction failed after retries: {last_error}")
        return story_text  # Fallback

    def validate_correction(self, original: str, corrected: str) -> bool:
        """
        Basic validation to ensure story wasn't significantly altered:
        - Corrected text is non-empty
        - Length is similar (no large additions/deletions)
        - Paragraph count is similar (structure preserved)
        - All numeric tokens preserved
        """
        if not corrected or not corrected.strip():
            return False

        original = original.strip()
        corrected = corrected.strip()

        len_orig = len(original)
        len_corr = len(corrected)

        if len_orig == 0:
            # Nothing to compare; if corrected not empty, accept
            return True

        length_ratio = len_corr / float(len_orig)

        # Allow some variation, but not huge (e.g. 60%–140% of original length)
        if not (0.6 <= length_ratio <= 1.4):
            logger.warning(
                f"Length ratio out of bounds (orig={len_orig}, corr={len_corr}, "
                f"ratio={length_ratio:.2f})."
            )
            return False

        # Check paragraph (non-empty line) counts
        orig_paras = [p for p in original.split("\n") if p.strip()]
        corr_paras = [p for p in corrected.split("\n") if p.strip()]

        if len(orig_paras) > 0:
            para_ratio = len(corr_paras) / float(len(orig_paras))
            # Allow modest paragraph restructuring, but not drastic
            if not (0.5 <= para_ratio <= 1.5):
                logger.warning(
                    f"Paragraph count ratio out of bounds "
                    f"(orig={len(orig_paras)}, corr={len(corr_paras)}, "
                    f"ratio={para_ratio:.2f})."
                )
                return False

        # Optional: check that all digits (years, dates, numbers) are preserved
        import re

        orig_numbers = re.findall(r"\d+", original)
        corr_numbers = re.findall(r"\d+", corrected)

        for num in set(orig_numbers):
            if num not in corr_numbers:
                logger.warning(f"Number '{num}' missing in corrected text.")
                return False

        # Passed basic checks -> likely only grammar/spelling fixed
        return True


# ------------------ Example usage (optional) ------------------ #
if __name__ == "__main__":
    # This block is only for local testing, not used by your Streamlit app.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    import os

    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        pass

    api_key = os.getenv("OPENAI_API_KEY", "")

    if not api_key:
        print("Set OPENAI_API_KEY in your environment to test this module directly.")
    else:
        sample_story = (
            "एकदा काय झाले की रमेश नावाचा मुलगा गावात राहत होता.\n"
            "त्याला नेहमी मोठ शहरात जायच होत आणि तिथे नोकरी करायची स्वप्न होत.\n"
            "पण तो घाबरायचा, कारण परिवार आणि गाव सोडण कठीण होत."
        )

        corrector = GrammarCorrector(api_key=api_key)

        corrected = corrector.correct_marathi_grammar(sample_story)

        print("\n--- ORIGINAL ---\n")
        print(sample_story)
        print("\n--- CORRECTED ---\n")
        print(corrected)
