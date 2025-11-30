import re
from typing import List, Dict


class TranscriptCleaner:
    def __init__(self):
        # Filler / discourse markers you want to reduce
        self.marathi_fillers: List[str] = ["अरे", "म्हणजे", "खरं तर", "बघ", "ठीक आहे"]

        # English / common metadata words (case-insensitive)
        self.metadata_patterns: List[str] = ["subscribe", "like", "share", "channel"]

        # Non-content / music / credits indicators
        self.non_content_patterns: List[str] = [
            "intro music",
            "outro music",
            "background music",
            "theme music",
            "bgm",
            "music starts",
            "music playing",
            "credits",
            "end screen",
            "thanks for watching",
            "धन्यवाद पाहिल्याबद्दल",  # Marathi "thanks for watching"
            "इंट्रो संगीत",
            "आउट्रो संगीत",
            "पार्श्वसंगीत",
        ]

        # Common OCR / spelling corrections – extend as needed
        self.marathi_corrections: Dict[str, str] = {
            "शयमची": "श्यामची",
            "महारष्ट्र": "महाराष्ट्र",
            "महाराष्ट": "महाराष्ट्र",
            "गोश्ट": "गोष्ट",
            "कहाणी": "कहाणी",  # placeholder example, keep key/value same if you want to catch variants later
        }

    # ---------- Public API ----------

    def clean_transcript(self, raw_transcript: str) -> str:
        """
        High-level cleaning pipeline:
        1. Remove timestamps and speaker labels
        2. Remove metadata / non-content lines
        3. Remove filler words/phrases
        4. Fix common Marathi spelling/OCR errors
        5. Normalize whitespace and punctuation, preserving paragraph breaks
        """
        if not raw_transcript:
            return ""

        text = raw_transcript

        # Step 1: Remove timestamps & speaker labels
        text = self._remove_timestamps(text)
        text = self._remove_speaker_labels(text)

        # Step 2: Remove metadata & non-content segments (line-based)
        text = self._remove_metadata_lines(text)
        text = self._remove_non_content_lines(text)

        # Step 3: Remove filler words
        text = self._remove_fillers(text)

        # Step 4: Fix common Marathi spelling errors
        text = self._fix_marathi_spelling(text)

        # Step 5: Normalize whitespace & punctuation, keep paragraph breaks
        text = self._normalize_text(text)

        return text

    # ---------- Cleaning steps ----------

    def _remove_timestamps(self, text: str) -> str:
        """
        Remove patterns like:
        [00:01:30], (00:10), 00:10, 1:02:15, etc.
        """
        # [00:01:30], (00:01), 00:01:30
        timestamp_pattern = r"\[?\(?\b\d{1,2}:\d{2}(?::\d{2})?\)?\]?"
        return re.sub(timestamp_pattern, "", text)

    def _remove_speaker_labels(self, text: str) -> str:
        """
        Remove speaker labels like:
        "Speaker 1: ", "Host:", "Narrator:" at the start of lines.
        """
        # Starts at line beginning, words/spaces/digits, then colon
        return re.sub(r"^[\w\s]+:\s+", "", text, flags=re.MULTILINE)

    def _remove_metadata_lines(self, text: str) -> str:
        """
        Remove lines that look like metadata:
        'Please subscribe', 'Like and share this channel', etc.
        """
        lines = text.splitlines()
        cleaned_lines = []

        for line in lines:
            lower_line = line.lower()
            if any(pattern in lower_line for pattern in self.metadata_patterns):
                # Drop this line
                continue
            cleaned_lines.append(line)

        return "\n".join(cleaned_lines)

    def _remove_non_content_lines(self, text: str) -> str:
        """
        Remove lines mentioning intro/outro/background music, credits, etc.
        """
        lines = text.splitlines()
        cleaned_lines = []

        for line in lines:
            lower_line = line.lower()
            if any(pattern in lower_line for pattern in self.non_content_patterns):
                continue
            cleaned_lines.append(line)

        return "\n".join(cleaned_lines)

    def _remove_fillers(self, text: str) -> str:
        """
        Remove common Marathi filler words/phrases.
        We do a fairly gentle removal using regex with surrounding whitespace.
        """
        for filler in self.marathi_fillers:
            # \s*FILLER\s* -> single space
            pattern = r"\s*" + re.escape(filler) + r"\s*"
            text = re.sub(pattern, " ", text)
        return text

    def _fix_marathi_spelling(self, text: str) -> str:
        """
        Replace common OCR/spelling mistakes using a simple dictionary.
        Word-boundary based, so we don't accidentally touch substrings.
        """
        for wrong, correct in self.marathi_corrections.items():
            pattern = r"\b" + re.escape(wrong) + r"\b"
            text = re.sub(pattern, correct, text)
        return text

    def _normalize_text(self, text: str) -> str:
        """
        Normalize whitespace and punctuation while preserving paragraph breaks:
        - Convert Windows newlines to \n
        - Collapse multiple spaces
        - Collapse multiple blank lines into a single blank line (paragraph separator)
        - Keep paragraphs (double newlines) but make each paragraph a continuous line
        """
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Split into paragraphs by 2+ newlines
        paragraphs = re.split(r"\n{2,}", text)
        normalized_paragraphs = []

        for para in paragraphs:
            # Remove empty lines inside paragraph and strip
            lines = [ln.strip() for ln in para.split("\n") if ln.strip()]
            if not lines:
                continue

            joined = " ".join(lines)

            # Collapse multiple spaces/tabs
            joined = re.sub(r"[ \t]+", " ", joined)

            # Add a space after sentence-ending punctuation if followed by non-space
            joined = re.sub(r"([.!?।])([^\s])", r"\1 \2", joined)

            normalized_paragraphs.append(joined.strip())

        # Re-join with exactly one blank line between paragraphs
        return "\n\n".join(normalized_paragraphs)


# =========================
# Unit Tests
# =========================

import unittest


class TestTranscriptCleaner(unittest.TestCase):
    def setUp(self):
        self.cleaner = TranscriptCleaner()

    def test_remove_timestamps(self):
        raw = "[00:01:30] ही एक मराठी गोष्ट आहे.\n00:02:15 पुढचा भाग."
        cleaned = self.cleaner._remove_timestamps(raw)
        self.assertNotIn("00:01:30", cleaned)
        self.assertNotIn("00:02:15", cleaned)
        self.assertIn("ही एक मराठी गोष्ट आहे.", cleaned)
        self.assertIn("पुढचा भाग.", cleaned)

    def test_remove_speaker_labels(self):
        raw = "Speaker 1: ही गोष्ट आज आपण ऐकू.\nNarrator: पुढे काय होते ते बघू."
        cleaned = self.cleaner._remove_speaker_labels(raw)
        self.assertNotIn("Speaker 1:", cleaned)
        self.assertNotIn("Narrator:", cleaned)
        self.assertIn("ही गोष्ट आज आपण ऐकू.", cleaned)
        self.assertIn("पुढे काय होते ते बघू.", cleaned)

    def test_remove_metadata_lines(self):
        raw = (
            "ही एक सुंदर गोष्ट आहे.\n"
            "Please subscribe to my channel.\n"
            "आमच्या channel ला like आणि share करा.\n"
            "आता गोष्ट सुरू होते."
        )
        cleaned = self.cleaner._remove_metadata_lines(raw)
        self.assertIn("ही एक सुंदर गोष्ट आहे.", cleaned)
        self.assertIn("आता गोष्ट सुरू होते.", cleaned)
        self.assertNotIn("subscribe", cleaned)
        self.assertNotIn("channel", cleaned)

    def test_remove_non_content_lines(self):
        raw = (
            "Intro music plays...\n"
            "ही खऱ्या अर्थाने प्रेरणादायी गोष्ट आहे.\n"
            "Background music continues.\n"
            "पुढचा भाग खूप रोचक आहे."
        )
        cleaned = self.cleaner._remove_non_content_lines(raw)
        self.assertIn("ही खऱ्या अर्थाने प्रेरणादायी गोष्ट आहे.", cleaned)
        self.assertIn("पुढचा भाग खूप रोचक आहे.", cleaned)
        self.assertNotIn("Intro music", cleaned)
        self.assertNotIn("Background music", cleaned)

    def test_remove_fillers(self):
        raw = "अरे मग म्हणतो की म्हणजे ही गोष्ट खरं तर खूप छान आहे बघ."
        cleaned = self.cleaner._remove_fillers(raw)
        self.assertNotIn("अरे", cleaned)
        self.assertNotIn("म्हणजे", cleaned)
        self.assertNotIn("खरं तर", cleaned)
        self.assertNotIn("बघ", cleaned)
        # Check that core content stays
        self.assertIn("ही गोष्ट", cleaned)
        self.assertIn("खूप छान आहे", cleaned)

    def test_fix_marathi_spelling(self):
        raw = "ही शयमची आई ची गोष्ट आहे. महारष्ट्रातील एका गावात घडलेली."
        cleaned = self.cleaner._fix_marathi_spelling(raw)
        self.assertIn("श्यामची", cleaned)
        self.assertIn("महाराष्ट्र", cleaned)
        self.assertNotIn("शयमची", cleaned)
        self.assertNotIn("महारष्ट्र", cleaned)

    def test_normalize_text_preserves_paragraphs(self):
        raw = (
            "ही पहिली ओळ आहे.   ही दुसरी ओळ आहे.\n"
            "   आणि थोडे अजून   शब्द.\n\n"
            "ही दुसऱ्या परिच्छेदाची  सुरुवात.\nतिथे पुढे गोष्ट वाढते."
        )
        cleaned = self.cleaner._normalize_text(raw)
        # Should have exactly one blank line (two newlines) between paragraphs
        self.assertIn("\n\n", cleaned)
        # No double spaces
        self.assertNotRegex(cleaned, r"  +")
        # Paragraphs should be continuous lines (no extra newlines inside)
        paragraphs = cleaned.split("\n\n")
        self.assertEqual(len(paragraphs), 2)
        for p in paragraphs:
            self.assertNotIn("\n", p)

    def test_full_clean_transcript_pipeline(self):
        raw = (
            "[00:00:10] Speaker 1: अरे subscribe करा channel ला.\n"
            "ही शयमची आई ची गोष्ट आहे.\n"
            "Intro music playing...\n"
            "म्हणजे खरं तर ही गोष्ट महारष्ट्रातील एका गावाची आहे."
        )
        cleaned = self.cleaner.clean_transcript(raw)

        # timestamps, speaker, metadata, non-content removed
        self.assertNotIn("00:00:10", cleaned)
        self.assertNotIn("Speaker 1:", cleaned)
        self.assertNotIn("subscribe", cleaned)
        self.assertNotIn("Intro music", cleaned)

        # fillers removed
        self.assertNotIn("अरे", cleaned)
        self.assertNotIn("म्हणजे", cleaned)
        self.assertNotIn("खरं तर", cleaned)

        # spelling fixed
        self.assertIn("श्यामची", cleaned)
        self.assertIn("महाराष्ट्रातील", cleaned)

        # still readable Marathi story-like text
        self.assertIn("ही श्यामची आई ची गोष्ट आहे", cleaned)


if __name__ == "__main__":
    unittest.main()
