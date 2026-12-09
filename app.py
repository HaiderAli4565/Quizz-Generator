import json
import os
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("🧠 AI Quiz Generator")
st.caption(f"Powered by Groq (`{DEFAULT_MODEL}`)")

# Sidebar configuration
with st.sidebar:
    st.header("Settings")
    api_key = os.getenv("GROQ_API_KEY") or st.text_input(
        "Groq API Key",
        type="password",
        help="Get an API key at console.groq.com",
    )
    model = st.selectbox(
        "Model",
        options=[
            "openai/gpt-oss-120b",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
        ],
        index=0,
    )
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    num_questions = st.slider("Number of Questions", min_value=3, max_value=10, value=5)

topic = st.text_input(
    "Enter a quiz topic",
    placeholder="e.g., Python decorators, World War II, Photosynthesis",
)


def generate_quiz(client: Groq, model_name: str, quiz_topic: str, level: str, count: int) -> list[dict]:
    prompt = f"""Generate a {count}-question multiple-choice quiz on "{quiz_topic}" at a "{level}" difficulty level.

Rules:
- Return ONLY valid JSON matching the schema.
- Each item must have exactly 4 distinct options in "options".
- "answer" must match one of the strings in "options" character-for-character.
"""

    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "You are a precise quiz generator that outputs strictly valid JSON."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.4,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "quiz_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "questions": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "question": {"type": "string"},
                                    "options": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "minItems": 4,
                                        "maxItems": 4,
                                    },
                                    "answer": {"type": "string"},
                                    "explanation": {"type": "string"},
                                },
                                "required": ["question", "options", "answer", "explanation"],
                                "additionalProperties": False,
                            },
                        }
                    },
                    "required": ["questions"],
                    "additionalProperties": False,
                },
            },
        },
    )

    raw_content = response.choices[0].message.content or "{}"
    parsed = json.loads(raw_content)
    questions = parsed.get("questions", [])
    if not isinstance(questions, list) or not questions:
        raise ValueError("Model returned an empty or malformed quiz list.")
    return questions


if st.button("Generate Quiz", type="primary"):
    if not api_key:
        st.error("Please provide your `GROQ_API_KEY` in the sidebar or a `.env` file.")
    elif not topic.strip():
        st.warning("Please enter a topic first.")
    else:
        with st.spinner("Generating your quiz..."):
            try:
                client = Groq(api_key=api_key)
                st.session_state.quiz_questions = generate_quiz(
                    client=client,
                    model_name=model,
                    quiz_topic=topic.strip(),
                    level=difficulty,
                    count=num_questions,
                )
                st.session_state.submitted = False
                st.session_state.user_answers = {}
            except (json.JSONDecodeError, ValueError) as exc:
                st.error(f"Could not parse quiz response: {exc}")
            except Exception as exc:
                st.error(f"Groq API error: {exc}")

# Render quiz if generated
if "quiz_questions" in st.session_state and st.session_state.quiz_questions:
    questions = st.session_state.quiz_questions
    st.divider()
    st.subheader(f"Quiz: {topic.strip() or 'Generated Topic'}")

    with st.form("quiz_form"):
        for idx, q in enumerate(questions):
            q_text = q.get("question", f"Question {idx + 1}")
            options = q.get("options", [])
            choice = st.radio(
                f"**{idx + 1}. {q_text}**",
                options=options,
                key=f"q_{idx}",
                index=None,
            )
            st.session_state.user_answers[idx] = choice

        submitted = st.form_submit_button("Submit Answers")

    if submitted:
        st.session_state.submitted = True

    if st.session_state.get("submitted"):
        score = 0
        st.divider()
        st.subheader("Results")

        for idx, q in enumerate(questions):
            correct_answer = q.get("answer")
            user_choice = st.session_state.user_answers.get(idx)
            explanation = q.get("explanation", "")

            if user_choice == correct_answer:
                score += 1
                st.success(f"Q{idx + 1}: Correct! ({correct_answer})")
            else:
                st.error(
                    f"Q{idx + 1}: Incorrect. Your answer: `{user_choice or 'None'}` | "
                    f"Correct answer: `{correct_answer}`"
                )

            if explanation:
                st.caption(f"Explanation: {explanation}")

        st.info(f"**Final Score: {score} / {len(questions)}**")
