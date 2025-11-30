from typing import Dict, Optional, Tuple


class StoryPromptBuilder:
    """
    Builds optimized prompts for Marathi story generation based on
    cleaned YouTube transcripts and optional user customizations.
    """

    def __init__(self, default_wpm: int = 90):
        """
        :param default_wpm: Approximate words per minute for narration.
                            90 wpm ≈ 1350 words for 15 minutes (within 1200–1500).
        """
        if default_wpm <= 0:
            raise ValueError("default_wpm must be a positive integer.")
        self.default_wpm = default_wpm

        self.base_prompt_template = (
            "ANALYZE this Marathi story transcript for theme, structure, and style:\n\n"
            "{cleaned_transcript}\n\n"
            "GENERATE a NEW Marathi story with these requirements:\n\n"
            "THEME & CONTEXT: Create a similar but original story in the same genre.\n"
            "CHARACTERS: Create completely different characters with Marathi names and authentic backgrounds.\n"
            "STORY STRUCTURE:\n"
            "- Beginning: Establish setting and characters naturally.\n"
            "- Middle: Develop conflict with emotional depth.\n"
            "- End: Provide satisfying resolution with cultural relevance.\n"
            "LENGTH REQUIREMENT: Generate approximately {min_words}-{max_words} words for a ~{duration_minutes}-minute video.\n"
            "CULTURAL AUTHENTICITY:\n"
            "- Use authentic Marathi family dynamics.\n"
            "- Include Maharashtra cultural references (food, festivals, traditions).\n"
            "- Natural Marathi dialogue with local idioms.\n"
            "- Emotional arcs resonating with Marathi audience.\n"
            "WRITING STYLE: Natural, conversational Marathi suitable for audio narration.\n"
            "OUTPUT: Pure Marathi story text only, no explanations or notes.\n"
        )

    # ------------------ Public API ------------------ #

    def build_trend_based_prompt(
        self,
        transcript: str,
        target_duration: int = 15,
        wpm: Optional[int] = None,
    ) -> str:
        """
        Build a standard trend-based story generation prompt using the base template.

        :param transcript: Cleaned Marathi transcript text.
        :param target_duration: Target video duration in minutes (positive integer).
        :param wpm: Optional override of words-per-minute; defaults to self.default_wpm.
        :return: Formatted prompt string ready for AI API.
        """
        self._validate_transcript(transcript)
        duration = self._validate_duration(target_duration)
        words_per_minute = self._validate_wpm(wpm or self.default_wpm)

        min_words, max_words = self._calculate_word_range(duration, words_per_minute)

        prompt = self.base_prompt_template.format(
            cleaned_transcript=transcript.strip(),
            min_words=min_words,
            max_words=max_words,
            duration_minutes=duration,
        )

        return prompt.strip()

    def build_custom_prompt(self, user_input: Dict) -> str:
        """
        Build a more customized prompt from user preferences.

        Expected keys in user_input (all optional except transcript):
          - "transcript": str (required) -> cleaned Marathi transcript
          - "target_duration": int (minutes, default 15)
          - "wpm": int (words per minute, optional)
          - "genre": str (e.g., 'family drama', 'moral story')
          - "theme": str (e.g., 'sacrifice in rural Maharashtra')
          - "character_notes": str (e.g., '3 siblings from a small town')
          - "tone": str (e.g., 'emotional and inspirational')
          - "extra_requirements": str (any extra constraints)

        :param user_input: Dictionary of customization parameters.
        :return: Formatted prompt string ready for AI API.
        """
        transcript = user_input.get("transcript", "")
        self._validate_transcript(transcript)

        duration = self._validate_duration(user_input.get("target_duration", 15))
        words_per_minute = self._validate_wpm(
            user_input.get("wpm", self.default_wpm)
        )
        min_words, max_words = self._calculate_word_range(duration, words_per_minute)

        genre = user_input.get("genre", "Marathi family / moral story")
        theme = user_input.get(
            "theme",
            "Create a similar but original story inspired by the core feelings and lessons from the transcript.",
        )
        character_notes = user_input.get(
            "character_notes",
            "Create completely new characters with realistic Marathi names, ages, and backgrounds.",
        )
        tone = user_input.get(
            "tone",
            "Emotional, engaging, and suitable for narration in a YouTube video.",
        )
        extra = user_input.get("extra_requirements", "").strip()

        # Build a more flexible custom template
        custom_template = (
            "ANALYZE this Marathi story transcript for theme, structure, and style:\n\n"
            "{cleaned_transcript}\n\n"
            "GENERATE a NEW Marathi story with these requirements:\n\n"
            f"GENRE: {genre}\n"
            f"THEME & CONTEXT: {theme}\n"
            f"CHARACTERS: {character_notes}\n"
            "STORY STRUCTURE:\n"
            "- Beginning: Establish setting, time, and characters in a natural way.\n"
            "- Middle: Develop conflict and emotional tension with depth.\n"
            "- End: Provide a satisfying and culturally rooted resolution.\n"
            f"LENGTH REQUIREMENT: Generate approximately {{min_words}}-{{max_words}} words "
            f"for a ~{{duration_minutes}}-minute video.\n"
            "CULTURAL AUTHENTICITY:\n"
            "- Use authentic Marathi family dynamics and social situations.\n"
            "- Include Maharashtra cultural references (food, festivals, village/city life, traditions).\n"
            "- Use natural Marathi dialogue with local idioms and expressions.\n"
            "- Emotional arcs should resonate strongly with Marathi audience of all ages.\n"
            f"WRITING STYLE: {tone}\n"
            "OUTPUT: Pure Marathi story text only, no explanations, headings, or English notes.\n"
        )

        if extra:
            custom_template += f"\nADDITIONAL REQUIREMENTS:\n{extra}\n"

        prompt = custom_template.format(
            cleaned_transcript=transcript.strip(),
            min_words=min_words,
            max_words=max_words,
            duration_minutes=duration,
        )

        return prompt.strip()

    # ------------------ Helpers / Validation ------------------ #

    def _calculate_word_range(
        self, duration_minutes: int, wpm: int
    ) -> Tuple[int, int]:
        """
        Calculate a reasonable word count range given duration and words per minute.

        We use a small +/- 15% band around the target word count.
        """
        target = duration_minutes * wpm
        delta = int(target * 0.15)

        min_words = max(300, target - delta)  # avoid extremely low values
        max_words = target + delta

        return min_words, max_words

    def _validate_transcript(self, transcript: str) -> None:
        if not isinstance(transcript, str):
            raise TypeError("transcript must be a string.")
        if not transcript.strip():
            raise ValueError("transcript cannot be empty.")

    def _validate_duration(self, duration: int) -> int:
        if not isinstance(duration, int):
            raise TypeError("target_duration must be an integer (minutes).")
        if duration <= 0:
            raise ValueError("target_duration must be a positive integer (minutes).")
        return duration

    def _validate_wpm(self, wpm: int) -> int:
        if not isinstance(wpm, int):
            raise TypeError("wpm must be an integer.")
        if wpm <= 0:
            raise ValueError("wpm must be a positive integer.")
        if wpm < 60 or wpm > 180:
            # Gentle warning via exception or could be a log; we choose exception to be explicit.
            raise ValueError("wpm looks unrealistic. Use a value between 60 and 180.")
        return wpm


# ------------------ Example Usage (optional) ------------------ #
if __name__ == "__main__":
    sample_transcript = (
        "ही एक प्रेरणादायी मराठी गोष्ट आहे, जिथे एक साधा मुलगा आपल्या कुटुंबासाठी "
        "मोठी स्वप्ने पाहतो आणि मेहनत करून त्यांना पूर्ण करतो."
    )

    builder = StoryPromptBuilder()

    # Trend-based default prompt
    prompt1 = builder.build_trend_based_prompt(sample_transcript, target_duration=15)
    print("TREND-BASED PROMPT:\n")
    print(prompt1)
    print("\n" + "=" * 80 + "\n")

    # Custom prompt
    user_config = {
        "transcript": sample_transcript,
        "target_duration": 20,
        "genre": "भावनिक कुटुंब कथेचा ड्रामा",
        "theme": "त्याग, स्वप्ने आणि ग्रामीण महाराष्ट्रातील संघर्ष",
        "character_notes": "एक कुटुंब – आई, वडील आणि दोन भावंडे, जे लहान गावातून मोठ्या शहरात येतात.",
        "tone": "खूप भावनिक, प्रेरणादायी आणि संवादप्रधान",
        "extra_requirements": "कथेच्या शेवटी हलकीशी आश्चर्यकारक वळण (twist) द्या.",
    }

    prompt2 = builder.build_custom_prompt(user_config)
    print("CUSTOM PROMPT:\n")
    print(prompt2)
