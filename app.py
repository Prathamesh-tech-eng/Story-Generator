import streamlit as st
from datetime import datetime
from typing import Dict, List
import logging
import textwrap
import time

from dotenv import load_dotenv
from marathi_story_app import MarathiStoryApp, load_config  # from orchestrator file

logging.basicConfig(level=logging.INFO)
load_dotenv()

WRITING_STYLE_OPTIONS: List[Dict[str, str]] = [
    {
        "value": "mythological_philosophical",
        "label": "Mythological & Philosophical Fiction",
        "description": (
            "Idealistic, psychological retellings inspired by works like 'Yayati' by V. S. Khandekar."
        ),
    },
    {
        "value": "historical_epic",
        "label": "Historical Epics (Maha-Katha)",
        "description": (
            "Grand, research-heavy narratives echoing 'Mrityunjaya' (Shivaji Sawant), 'Shriman Yogi' (Ranjit Desai), and 'Panipat' (Vishwas Patil)."
        ),
    },
    {
        "value": "dalit_autobiographical",
        "label": "Dalit Literature (Autobiographical)",
        "description": (
            "Unfiltered, raw voices influenced by 'Baluta' (Daya Pawar) and 'Fakira' (Anna Bhau Sathe)."
        ),
    },
    {
        "value": "rural_realism",
        "label": "Rural Realism (Gramin Sahitya)",
        "description": (
            "Compassionate village-life detail reminiscent of 'Bangarwadi' or 'Garambicha Bapu' by Venkatesh Madgulkar."
        ),
    },
    {
        "value": "humorous_satire",
        "label": "Humorous & Satirical Sketch",
        "description": (
            "Witty character sketches in the spirit of Pu La Deshpande's 'Vyakti Ani Valli' and 'Batatyachi Chaal'."
        ),
    },
    {
        "value": "experimental_anti_novel",
        "label": "Experimental / Anti-Novel",
        "description": (
            "Fragmented, introspective voices inspired by 'Kosala' (Bhalchandra Nemade) or 'Upara' (Laxman Mane)."
        ),
    },
    {
        "value": "social_moralistic",
        "label": "Social & Moralistic Classics",
        "description": (
            "Emotional, value-driven tone like 'Shyamchi Aai' (Sane Guruji) or 'Pan Lakshat Kon Gheto' (H. N. Apte)."
        ),
    },
    {
        "value": "psychological_thriller",
        "label": "Psychological Thriller & Suspense",
        "description": (
            "Fast, tense mysteries channeling 'Samantar' (Suhas Shirvalkar) and Ratnakar Matkari's thrillers."
        ),
    },
]


# ============ Streamlit App ============

def main():
    st.set_page_config(
        page_title="Marathi Story Generator",
        layout="wide",
        page_icon="📖",
    )

    # Marathi-friendly font
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap');
        html, body, [class*="css"]  {
            font-family: 'Noto Sans Devanagari', sans-serif;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Initialize session state
    if "generated_stories" not in st.session_state:
        st.session_state.generated_stories = []  # list of dicts

    # Initialize orchestrator once
    if "story_app" not in st.session_state:
        cfg = load_config("config.yaml")
        st.session_state.story_app = MarathiStoryApp(cfg)

    app: MarathiStoryApp = st.session_state.story_app

    st.title("📖 मराठी स्टोरी जनरेटर")

    # Sidebar navigation
    page = st.sidebar.selectbox(
        "Navigation", ["Trend-Based", "Custom Story", "History"]
    )

    if page == "Trend-Based":
        render_trend_based_page(app)
    elif page == "Custom Story":
        render_custom_story_page(app)
    elif page == "History":
        render_history_page()


# ============ Trend-Based Page ============

def render_trend_based_page(app: MarathiStoryApp):
    st.header("🔥 Trending-Based Story Generator")

    st.write(
        "YouTube वरच्या ट्रेंडिंग मराठी गोष्टींवर आधारित नवीन कथा तयार करा. "
        "संपूर्ण प्रक्रिया स्वयंचलित: ट्रान्सक्रिप्ट → स्टोरी जनरेशन → ग्रामर करेक्शन."
    )

    if "trend_latest_result" not in st.session_state:
        st.session_state.trend_latest_result = None
    if "trend_custom_result" not in st.session_state:
        st.session_state.trend_custom_result = None

    col1, col2 = st.columns([2, 1])

    with col2:
        st.subheader("Actions")
        fetch_btn = st.button("🚀 Fetch Trending & Generate Story", use_container_width=True)

    progress_placeholder = st.empty()
    status_placeholder = st.empty()

    if fetch_btn:
        try:
            progress = progress_placeholder.progress(0)
            status_placeholder.info("Step 1/4: Fetching trending transcript...")

            t0 = time.perf_counter()
            result = app.generate_from_trends()
            elapsed = time.perf_counter() - t0

            if not result["success"]:
                status_placeholder.error(f"Pipeline failed: {result['error']}")
                logging.error(result["error"])
                st.session_state.trend_latest_result = None
                return

            progress.progress(100)
            status_placeholder.success(f"Done in {elapsed:.2f} seconds ✅")

            st.session_state.trend_latest_result = result
            st.session_state.trend_custom_result = None  # clear previous remix when new transcript arrives

            # Save to history
            record = {
                "type": "trend",
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "meta": {
                    "source": result["trend_source"],
                    "metrics": result["metrics"],
                },
                "data": {
                    "original_transcript": result["cleaned_transcript"],
                    "raw_story": result["raw_story"],
                    "corrected_story": result["generated_story"],
                },
            }
            st.session_state.generated_stories.append(record)

        except Exception as e:
            logging.exception(e)
            status_placeholder.error(f"Error during trend-based generation: {e}")

    current_trend = st.session_state.get("trend_latest_result")

    if current_trend and current_trend.get("success"):
        video_meta = current_trend.get("video_meta", {})
        video_id = current_trend.get("trend_video_id")
        youtube_url = f"https://youtu.be/{video_id}" if video_id else None

        st.subheader("📺 Source Video Details")
        details_lines = [
            f"**Title:** {current_trend.get('trend_source', 'Trending Story')}",
            f"**Channel:** {video_meta.get('channel', 'Unknown')}",
            f"**Views:** {video_meta.get('view_count', 'N/A')}",
        ]
        if youtube_url:
            details_lines.append(f"**Watch:** {youtube_url}")

        st.markdown("<br>".join(details_lines), unsafe_allow_html=True)

        st.subheader("✅ Final Story")
        _render_copy_edit_block(
            label="Final Story",
            text=current_trend["generated_story"],
            key_prefix="trend_final",
            allow_download=True,
            filename_prefix="trend_story_final",
        )

        _render_trend_customizer(
            app=app,
            cleaned_transcript=current_trend["cleaned_transcript"],
            source_title=current_trend.get("trend_source", "Trending Story"),
        )


def _render_trend_customizer(app: MarathiStoryApp, cleaned_transcript: str, source_title: str):
    st.subheader("🎛 Customize This Trending Transcript")
    st.write(
        "ट्रेंडिंग ट्रान्सक्रिप्टचा संदर्भ वापरून Custom Story Generator मधून नवीन आवृत्ती तयार करा."
    )

    default_idea = f"{source_title} वर आधारित नवीन कथा"

    with st.expander("Custom Remix Options", expanded=False):
        with st.form("trend_custom_form"):
            idea = st.text_area(
                "Remix Idea",
                help="तुमच्या बदलांची कल्पना लिहा.",
                value=default_idea,
            )

            genre = st.selectbox(
                "Genre",
                ["Family", "Drama", "Comedy", "Horror", "Spiritual", "Romantic"],
                key="trend_custom_genre",
            )

            style_value = _writing_style_select(
                "Writing Style",
                key_prefix="trend_custom",
                default_value="social_moralistic",
            )

            word_count = st.selectbox(
                "Word Count",
                [1000, 1500, 2000, 3000, 4000],
                index=1,
                key="trend_custom_wordcount",
            )

            parts = st.slider(
                "Number of Parts",
                min_value=1,
                max_value=5,
                value=3,
                key="trend_custom_parts",
            )

            twists = st.slider(
                "Number of Twists",
                min_value=0,
                max_value=10,
                value=2,
                key="trend_custom_twists",
            )

            include_real_world = st.checkbox(
                "Include Real-World References",
                value=True,
                key="trend_custom_real_world",
            )

            characters_raw = st.text_input(
                "Characters (comma separated)",
                value="मुख्य पात्र, कुटुंब",
                key="trend_custom_characters",
            )

            historical_context = st.text_area(
                "Historical Context",
                help="जर ही कथा विशिष्ट काळ/घटनेवर आधारित असावी असे वाटत असेल तर येथे नमूद करा.",
                key="trend_custom_historical",
            )

            remix_submitted = st.form_submit_button("🎨 Generate Custom Remix")

        if remix_submitted:
            if not idea.strip():
                st.error("Please describe the remix idea.")
            else:
                characters = [c.strip() for c in characters_raw.split(",") if c.strip()]
                if not characters:
                    characters = ["मुख्य पात्र"]

                user_input = {
                    "basic_idea": idea.strip(),
                    "genre": genre.lower(),
                    "writing_style": style_value,
                    "word_count": int(word_count),
                    "parts": int(parts),
                    "characters": characters,
                    "include_real_world": bool(include_real_world),
                    "twists": int(twists),
                    "reference_transcript": cleaned_transcript,
                    "historical_context": historical_context.strip(),
                }

                with st.spinner("Generating remix using Custom Story Generator..."):
                    remix_result = app.generate_custom_story(user_input)

                if not remix_result["success"]:
                    st.error(f"Custom remix failed: {remix_result['error']}")
                else:
                    st.success("Custom remix ready! ✅")
                    st.session_state.trend_custom_result = {
                        "parts_raw": remix_result["parts_raw"],
                        "parts_corrected": remix_result["parts_corrected"],
                        "meta": {
                            "source_title": source_title,
                            "user_input": {k: v for k, v in user_input.items() if k != "reference_transcript"},
                            "metrics": remix_result["metrics"],
                        },
                    }

                    record = {
                        "type": "trend_remix",
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                        "meta": {
                            "source_title": source_title,
                            "user_input": {k: v for k, v in user_input.items() if k != "reference_transcript"},
                            "metrics": remix_result["metrics"],
                        },
                        "data": {
                            "parts_raw": remix_result["parts_raw"],
                            "parts_corrected": remix_result["parts_corrected"],
                            "reference_excerpt": textwrap.shorten(
                                cleaned_transcript, width=250, placeholder="..."
                            ),
                        },
                    }
                    st.session_state.generated_stories.append(record)

    remix_data = st.session_state.get("trend_custom_result")

    if remix_data:
        parts_corrected = remix_data.get("parts_corrected", {})
        if parts_corrected:
            st.subheader("🎧 Custom Remix Output")
            tabs = st.tabs([f"Part {idx}" for idx in range(1, len(parts_corrected) + 1)])
            for idx, tab in enumerate(tabs, start=1):
                key = f"part_{idx}"
                with tab:
                    _render_copy_edit_block(
                        label=f"Part {idx} (Corrected)",
                        text=parts_corrected.get(key, "या भागासाठी डेटा उपलब्ध नाही."),
                        key_prefix=f"trend_custom_part_{idx}",
                        allow_download=True,
                        filename_prefix=f"trend_custom_part_{idx}",
                    )

# ============ Custom Story Page ============

def render_custom_story_page(app):
    st.header("✍️ Custom Story Generator")

    st.write("आपल्या कल्पनेवर आधारित एक नवीन मराठी कथा तयार करा.")

    if "custom_story_run_id" not in st.session_state:
        st.session_state.custom_story_run_id = 0

    with st.form("custom_story_form"):
        idea = st.text_area(
            "Your Story Idea (तुमची कथा कल्पना लिहा)",
            help="उदा. 'एका गावातील मुलाच्या स्वप्नांचा प्रवास, कुटुंबाचा संघर्ष आणि शेवटचा विजय'",
        )

        genre = st.selectbox(
            "Genre (प्रकार)",
            ["Family", "Drama", "Comedy", "Horror", "Spiritual", "Romantic"],
        )

        # 💡 richer writing styles
        style_value = _writing_style_select(
            "Writing Style (शैली)",
            key_prefix="custom",
            default_value="social_moralistic",
        )

        word_count = st.selectbox(
            "Word Count",
            [1000, 1500, 2000, 3000, 4000],
            index=1,
        )

        parts = st.slider("Number of Parts (भागांची संख्या)", min_value=1, max_value=5, value=3)

        # ⭐ NEW: twists slider
        twists = st.slider(
            "Number of major twists / turns (महत्वाची वळणे)",
            min_value=0,
            max_value=10,
            value=2,
        )

        include_real_world = st.checkbox(
            "Include Real-World Scenarios (खऱ्या जगातील संदर्भ वापरा)", value=True
        )

        characters_raw = st.text_input(
            "Characters (comma separated) पात्रांची यादी",
            help="उदा. 'सागर, आई, बाबा, आजोबा, मित्र रोहन'",
        )

        historical_context = st.text_area(
            "Historical Context (ऐतिहासिक संदर्भ)",
            help="उदा. '१६८० मधील मराठी साम्राज्याची राजकीय पार्श्वभूमी' किंवा '१९७० च्या महाराष्ट्रातील शहरी स्थलांतर'. रिकामे ठेवले तरी चालेल.",
        )

        submitted = st.form_submit_button("✨ Generate Custom Story")

    if submitted:
        if not idea.strip():
            st.error("Please enter a basic story idea.")
            return

        try:
            characters = [
                c.strip() for c in characters_raw.split(",") if c.strip()
            ] or ["मुख्य पात्र"]

            # Map to backend expected values (lowercase)
            backend_genre = genre.lower()

            user_input = {
                "basic_idea": idea.strip(),
                "genre": backend_genre,
                "writing_style": style_value,
                "word_count": int(word_count),
                "parts": int(parts),
                "characters": characters,
                "include_real_world": bool(include_real_world),
                "twists": int(twists),   # ⭐ pass twists to backend
                "historical_context": historical_context.strip(),
            }

            with st.spinner("Generating your custom Marathi story..."):
                result = app.generate_custom_story(user_input)

            if not result["success"]:
                st.error(f"Failed to generate custom story: {result['error']}")
                return

            parts_raw = result["parts_raw"]
            parts_corrected = result["parts_corrected"]

            # Save to history
            record = {
                "type": "custom",
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "meta": {
                    "user_input": user_input,
                    "metrics": result["metrics"],
                },
                "data": {
                    "parts_raw": parts_raw,
                    "parts_corrected": parts_corrected,
                },
            }
            st.session_state.generated_stories.append(record)
            st.session_state.custom_story_run_id += 1

            st.success("Story generated successfully! ✅")

            # Tabbed interface for parts
            tabs = st.tabs([f"Part {i}" for i in range(1, parts + 1)])
            for idx, tab in enumerate(tabs, start=1):
                with tab:
                    key = f"part_{idx}"
                    text = parts_corrected.get(
                        key, "या भागासाठी कथा तयार झाली नाही."
                    )
                    _render_copy_edit_block(
                        label=f"Part {idx} (Corrected)",
                        text=text,
                        key_prefix=f"custom_run_{st.session_state.custom_story_run_id}_part_{idx}",
                        allow_download=True,
                        filename_prefix=f"custom_story_part_{idx}",
                    )

        except Exception as e:
            logging.exception(e)
            st.error(f"Failed to generate custom story: {e}")

# ============ History Page ============

def render_history_page():
    st.header("🕒 History")

    if not st.session_state.generated_stories:
        st.info("No stories generated yet.")
        return

    for idx, record in enumerate(reversed(st.session_state.generated_stories), start=1):
        record_type = record["type"]
        timestamp = record["timestamp"]

        with st.expander(f"{idx}. [{record_type.upper()}] - {timestamp}"):
            if record_type == "trend":
                data = record["data"]
                st.markdown("**Original Transcript (snippet):**")
                st.write(
                    textwrap.shorten(
                        data["original_transcript"], width=200, placeholder="..."
                    )
                )

                st.markdown("**Final Corrected Story (snippet):**")
                st.write(
                    textwrap.shorten(
                        data["corrected_story"], width=200, placeholder="..."
                    )
                )

                if st.button("View Full Corrected Story", key=f"view_trend_{idx}"):
                    st.text_area(
                        "Corrected Story",
                        value=data["corrected_story"],
                        height=300,
                    )

            elif record_type == "custom":
                data = record["data"]
                user_input = record["meta"]["user_input"]
                st.markdown("**Idea:** " + user_input["basic_idea"])
                st.markdown(
                    f"**Genre:** {user_input['genre']} | **Style:** {_format_style_label(user_input.get('writing_style', ''))} | "
                    f"**Word Count:** {user_input['word_count']} | **Parts:** {user_input['parts']}"
                )

                parts = data["parts_corrected"]
                part_tabs = st.tabs(list(parts.keys()))
                for tab_name, (part_key, content) in zip(part_tabs, parts.items()):
                    with tab_name:
                        _render_copy_edit_block(
                            label=f"{part_key}",
                            text=content,
                            key_prefix=f"history_{idx}_{part_key}",
                            allow_download=True,
                            filename_prefix=f"history_{idx}_{part_key}",
                        )
            elif record_type == "trend_remix":
                data = record["data"]
                meta = record["meta"]

                st.markdown(
                    f"**Source Trend:** {meta.get('source_title', 'Unknown Title')}"
                )
                st.markdown(
                    f"**Remix Idea:** {meta.get('user_input', {}).get('basic_idea', 'N/A')}"
                )
                remix_style = meta.get('user_input', {}).get('writing_style')
                if remix_style:
                    st.markdown(f"**Style:** {_format_style_label(remix_style)}")
                st.markdown(
                    f"**Reference Transcript (snippet):** {data.get('reference_excerpt', 'N/A')}"
                )

                parts = data.get("parts_corrected", {})
                if parts:
                    part_tabs = st.tabs(list(parts.keys()))
                    for tab_name, (part_key, content) in zip(part_tabs, parts.items()):
                        with tab_name:
                            _render_copy_edit_block(
                                label=f"{part_key}",
                                text=content,
                                key_prefix=f"history_{idx}_{part_key}",
                                allow_download=True,
                                filename_prefix=f"history_{idx}_{part_key}",
                            )


# ============ Reusable UI Helpers ============

def _writing_style_select(label: str, key_prefix: str, default_value: str = "mythological_philosophical") -> str:
    style_labels = [opt["label"] for opt in WRITING_STYLE_OPTIONS]
    default_label = next(
        (opt["label"] for opt in WRITING_STYLE_OPTIONS if opt["value"] == default_value),
        style_labels[0],
    )
    default_index = style_labels.index(default_label)
    selected_label = st.selectbox(
        label,
        style_labels,
        index=default_index,
        key=f"{key_prefix}_style",
    )
    selected_option = next(opt for opt in WRITING_STYLE_OPTIONS if opt["label"] == selected_label)
    st.caption(selected_option["description"])
    return selected_option["value"]


def _format_style_label(style_value: str) -> str:
    for opt in WRITING_STYLE_OPTIONS:
        if opt["value"] == style_value:
            return opt["label"]
    if not style_value:
        return "-"
    # Fallback: prettify by replacing underscores
    return style_value.replace("_", " ").title()


def _render_copy_edit_block(
    label: str,
    text: str,
    key_prefix: str,
    allow_download: bool = False,
    filename_prefix: str = "story",
):
    st.markdown(f"**{label}**")

    edit_key = f"{key_prefix}_edit_mode"
    if edit_key not in st.session_state:
        st.session_state[edit_key] = False

    cols = st.columns([1, 1, 2])
    with cols[0]:
        if st.button(
            "✏️ Edit" if not st.session_state[edit_key] else "✅ Done",
            key=f"{key_prefix}_edit_btn",
        ):
            st.session_state[edit_key] = not st.session_state[edit_key]

    with cols[1]:
        st.code("कॉपी करण्यासाठी वरच्या उजवीकडील आयकॉन वापरा.", language="")

    if st.session_state[edit_key]:
        edited_text = st.text_area(
            "Edit Text",
            value=text,
            height=250,
            key=f"{key_prefix}_editable_text",
        )
        text_to_show = edited_text
    else:
        text_to_show = text
        st.text_area(
            "Text",
            value=text_to_show,
            height=250,
            key=f"{key_prefix}_readonly_text",
        )

    if allow_download:
        st.download_button(
            "⬇️ Download as .txt",
            data=text_to_show,
            file_name=f"{filename_prefix}.txt",
            mime="text/plain",
            key=f"{key_prefix}_download_btn",
        )


if __name__ == "__main__":
    main()
