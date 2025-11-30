import logging
import time
from typing import Dict, List, Optional, TYPE_CHECKING
import importlib

from story_prompt_builder import StoryPromptBuilder

if TYPE_CHECKING:
    from openai import OpenAI  # type: ignore

try:
    _openai_mod = importlib.import_module("openai")
    OpenAI = getattr(_openai_mod, "OpenAI", None)
except Exception:
    OpenAI = None


class CustomStoryGenerator:
    """Generates a custom Marathi story with structured multi-part output."""

    def __init__(
        self,
        api_key: str,
        prompt_builder: StoryPromptBuilder,
        model: str = "gpt-4.1-mini",
        max_retries: int = 3,
        retry_backoff: float = 1.5,
    ):
        self.prompt_builder = prompt_builder
        self.model = model
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff

        if OpenAI:
            self.client = OpenAI(api_key=api_key)
        else:
            logging.warning("OpenAI client missing — returning original prompt.")
            self.client = None

    # ---------------------------------------------------------
    # MAIN FUNCTION
    # ---------------------------------------------------------

    def generate_custom_story(self, user_input: Dict) -> Dict[str, str]:
        """Full pipeline: validate → prompt build → API call → part segmentation."""

        self._validate_user_input(user_input)

        reference_transcript = user_input.get("reference_transcript")
        if reference_transcript:
            reference_transcript = self._prepare_reference_transcript(reference_transcript)

        # Build final AI prompt
        prompt = self._build_prompt(user_input, reference_transcript)

        story_text = self._call_model(prompt)
        if not story_text:
            raise RuntimeError("Story generation failed — no text returned.")

        # Split text into correct number of parts
        parts = self._segment_story(story_text, user_input["parts"])

        return parts

    # ---------------------------------------------------------
    # SUPPORTING LOGIC
    # ---------------------------------------------------------

    def _calculate_part_lengths(self, total_words: int, parts: int) -> List[int]:
        """Split total desired word count evenly across number of parts."""
        per_part = total_words // parts
        return [per_part] * parts

    def _build_prompt(
        self,
        user_input: Dict,
        reference_transcript: Optional[str] = None,
    ) -> str:
        """
        Create final instructive prompt based on user input and required format.
        Includes:
        - genre
        - writing style flavour
        - number of twists
        - optional historical context
        """
        basic_idea = user_input["basic_idea"]
        genre = user_input["genre"]
        writing_style = user_input["writing_style"].strip().lower()
        word_count = user_input["word_count"]
        parts = user_input["parts"]
        characters = ", ".join(user_input["characters"])
        include_real_world = user_input["include_real_world"]
        twists = user_input.get("twists", 2)  # default if missing
        historical_context = user_input.get("historical_context", "").strip()

        # Map some popular style labels to more detailed behaviour
        style_instructions_map = {
            "mythological_philosophical": (
                "- Emulate the elevated, introspective tone of V. S. Khandekar's 'Yayati'.\n"
                "- Explore karma, sacrifice, and moral dilemmas through poetic Marathi prose.\n"
            ),
            "historical_epic": (
                "- Deliver a grand, research-rich narrative inspired by Shivaji Sawant's 'Mrityunjaya', Ranjit Desai's 'Shriman Yogi', and Vishwas Patil's 'Panipat'.\n"
                "- Blend battlefield scale with intimate human conflicts and duty towards the realm.\n"
            ),
            "dalit_autobiographical": (
                "- Use raw, first-person honesty reminiscent of Daya Pawar's 'Baluta' and Anna Bhau Sathe's 'Fakira'.\n"
                "- Highlight systemic injustice, resilience, and dignity with colloquial yet powerful language.\n"
            ),
            "rural_realism": (
                "- Paint compassionate village-life portraits like Venkatesh Madgulkar's 'Bangarwadi'.\n"
                "- Showcase dialects, farming rhythms, and the bond between people and the land.\n"
            ),
            "humorous_satire": (
                "- Channel Pu La Deshpande's wit from 'Vyakti Ani Valli' and 'Batatyachi Chaal'.\n"
                "- Craft eccentric characters, playful banter, and gentle social satire.\n"
            ),
            "experimental_anti_novel": (
                "- Break linear structure like Bhalchandra Nemade's 'Kosala' or Laxman Mane's 'Upara'.\n"
                "- Use fragmented, introspective narration that questions identity and purpose.\n"
            ),
            "social_moralistic": (
                "- Deliver emotional, value-driven lessons inspired by 'Shyamchi Aai' (Sane Guruji) and 'Pan Lakshat Kon Gheto'.\n"
                "- Highlight sacrifice, family ethics, and moral growth in accessible Marathi.\n"
            ),
            "psychological_thriller": (
                "- Maintain relentless suspense akin to Suhas Shirvalkar's 'Samantar' and Ratnakar Matkari's thrillers.\n"
                "- Dive into conflicted minds, moral ambiguity, and twisty investigations.\n"
            ),
            # Legacy fallbacks for earlier UI values
            "emotional": "- Emphasize inner feelings, relationships, and emotional conflict.\n- Use heartfelt, soft, and expressive Marathi language.\n",
            "conversational": "- Use simple, natural, spoken-style Marathi.\n- Include casual dialogue like real conversations in Maharashtra.\n",
            "humorous": "- Add light humour, witty remarks and situational comedy.\n- Keep tone playful, but do not break story immersion.\n",
            "traditional": "- Use traditional Marathi storytelling tone.\n- Include cultural references like गाव, वाडा, शेत, सण, पारंपरिक मूल्ये.\n",
            "modern": "- Use a modern, urban Marathi tone.\n- Include references to current lifestyle, city life, technology, etc.\n",
            "cinematic": "- Write scenes visually, like a movie script.\n- Focus on dramatic entries, strong visuals, and pacing.\n",
            "poetic": "- Use slightly poetic and lyrical language.\n- Add metaphors and imagery, but keep story clear.\n",
            "thriller": "- Maintain suspense and mystery.\n- Reveal information slowly and keep readers guessing.\n",
            "satirical": "- Add light satire on society, without being offensive.\n- Use humour to comment on everyday social habits.\n",
        }

        extra_style_instructions = style_instructions_map.get(
            writing_style,
            "- Use a natural, engaging Marathi narrative style.\n"
        )

        if historical_context:
            historical_line = f"HISTORICAL CONTEXT TO HONOUR: {historical_context}"
        else:
            historical_line = (
                "HISTORICAL CONTEXT: Develop an authentic backdrop; ensure dates, customs, and socio-political cues feel believable."
            )

        reference_section = ""
        if reference_transcript:
            reference_section = (
                "\nREFERENCE SOURCE TRANSCRIPT (cleaned):\n"
                f"{reference_transcript.strip()}\n\n"
                "Use the reference transcript strictly as inspiration for tone, pacing, and cultural cues.\n"
                "Create a completely fresh plot with new characters while keeping emotional authenticity.\n"
            )

        base_template = f"""
GENERATE a Marathi story with these specifications:

STORY CONCEPT: {basic_idea}
GENRE: {genre}
WRITING STYLE: {writing_style} (inspired by popular Marathi storytelling styles)
TARGET LENGTH: {word_count} words divided into {parts} parts
CHARACTERS: {characters}
REAL-WORLD ELEMENTS: {include_real_world}
NUMBER OF MAJOR TWISTS: {twists}
{historical_line}

GENERATION INSTRUCTIONS:
- Create story in {parts} continuous parts.
- Each part should be ~{word_count // parts} words.
- Maintain consistent characters throughout.
- Insert approximately {twists} major plot twists spread naturally across the story.
- Each twist should feel meaningful (betrayal, secret reveal, unexpected decision, moral flip, etc.).
- Each part should end with a natural suspense or emotional pause.
- Include natural Marathi cultural references, festivals, speech patterns, and family dynamics.
- Use natural flowing Marathi sentences suitable for narration.
- Add natural dialogue with realistic tone.

WRITING STYLE BEHAVIOUR:
{extra_style_instructions}
- Do NOT mix English unnecessarily. Keep Marathi as primary language.
{reference_section}

OUTPUT FORMAT:
Part 1:
[content]

Part 2:
[content]

...

Generate ONLY the story text in Marathi, no commentary or explanation.
"""
        return base_template.strip()

    def _prepare_reference_transcript(self, transcript: str, max_words: int = 2000) -> str:
        """Trim extremely long transcripts so prompt stays within model limits."""
        words = transcript.split()
        if len(words) <= max_words:
            return transcript.strip()

        trimmed = " ".join(words[:max_words])
        return (
            f"{trimmed}\n\n[Transcript truncated to first {max_words} words for prompt brevity.]"
        )


    def _call_model(self, prompt: str) -> str:
        """Call model with retry logic."""
        if self.client is None:
            logging.error("No AI client available. Cannot generate story.")
            return ""

        last_error: Optional[Exception] = None

        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a professional Marathi storyteller. "
                                "Write ONLY Marathi text."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.7,
                )

                # Safely extract the returned text: the response structure may be dict-like or object-like,
                # and content may be None, so guard before calling strip().
                output = ""
                try:
                    choice = response.choices[0]
                    # message may be an attribute or a dict value
                    if isinstance(choice, dict):
                        msg = choice.get("message")
                    else:
                        msg = getattr(choice, "message", None)

                    if msg is None:
                        # fall back to older or alternative fields
                        if isinstance(choice, dict):
                            content = choice.get("text") or choice.get("content")
                        else:
                            content = getattr(choice, "text", None) or getattr(choice, "content", None)
                    else:
                        if isinstance(msg, dict):
                            content = msg.get("content")
                        else:
                            content = getattr(msg, "content", None)

                    if content:
                        output = content.strip()
                except Exception:
                    output = ""

                if output:
                    return output

            except Exception as e:
                last_error = e
                logging.error(f"[Attempt {attempt+1}/{self.max_retries}] Error: {e}")
                time.sleep(self.retry_backoff * (attempt + 1))

        logging.error(f"Final model failure: {last_error}")
        return ""

    def _segment_story(self, full_text: str, parts: int) -> Dict[str, str]:
        """
        Extract text based on expected markers:
        "Part 1:" , "Part 2:" .... if not present → auto split.
        """
        result: Dict[str, str] = {}

        # Normalize formatting
        normalized = full_text.replace("भाग", "Part").strip()

        # Try structured pattern extraction
        split_pattern = normalized.split("Part ")

        if len(split_pattern) > parts:
            # Formal segmentation found
            for part_text in split_pattern:
                part_text = part_text.strip()
                if not part_text or not part_text[0].isdigit():
                    continue

                num = part_text[0]  # e.g., "1"
                clean = part_text[2:].strip()  # remove "1:" prefix
                result[f"part_{num}"] = clean
        else:
            # Fallback: just split evenly by paragraphs
            paragraphs = normalized.split("\n\n")
            chunk_size = max(1, len(paragraphs) // parts)

            for i in range(parts):
                chunk = paragraphs[i * chunk_size: (i + 1) * chunk_size]
                result[f"part_{i+1}"] = "\n\n".join(chunk).strip()

        return result

    # ---------------------------------------------------------
    # VALIDATION
    # ---------------------------------------------------------

    def _validate_user_input(self, data: Dict):
        required_fields = [
            "basic_idea",
            "genre",
            "writing_style",
            "word_count",
            "parts",
            "characters",
            "include_real_world",
            "twists",
        ]


        for field in required_fields:
            if field not in data:
                raise ValueError(f"Missing required field: {field}")

        if "reference_transcript" in data and not isinstance(data["reference_transcript"], str):
            raise ValueError("reference_transcript must be a string when provided.")

        if not isinstance(data["writing_style"], str) or not data["writing_style"].strip():
            raise ValueError("writing_style must be a non-empty string.")

        if "historical_context" in data and data["historical_context"] is not None:
            if not isinstance(data["historical_context"], str):
                raise ValueError("historical_context must be a string when provided.")

        if not isinstance(data["characters"], list) or len(data["characters"]) == 0:
            raise ValueError("characters must be a non-empty list.")

        if data["parts"] < 1 or data["parts"] > 10:
            raise ValueError("parts must be between 1–10.")

        if data["word_count"] < 500:
            raise ValueError("Minimum word count should be at least 500.")
        
        if not isinstance(data["twists"], int) or data["twists"] < 0 or data["twists"] > 10:
            raise ValueError("twists must be an integer between 0 and 10.")


        if data["genre"] not in [
            "comedy",
            "horror",
            "spiritual",
            "family",
            "drama",
            "romantic",
        ]:
            raise ValueError("Invalid genre selected.")


# ------------------------ Example CLI Run ------------------------

# if __name__ == "__main__":
#     logging.basicConfig(level=logging.INFO)

#     sample_input = {
#         "basic_idea": "एका गावातील मुलाला त्याच्या स्वप्नांच्या प्रवासात येणारी अडचण",
#         "genre": "family",
#         "writing_style": "emotional",
#         "word_count": 1200,
#         "parts": 3,
#         "characters": ["सागर", "आई", "आजोबा", "मित्र रोहन"],
#         "include_real_world": True,
#     }

#     API_KEY = "YOUR_KEY"
#     prompt_builder = StoryPromptBuilder()
#     generator = CustomStoryGenerator(API_KEY, prompt_builder)

#     output = generator.generate_custom_story(sample_input)

#     for part, text in output.items():
#         print(f"\n--- {part.upper()} ---\n{text}\n")
