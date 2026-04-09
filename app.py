from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import AppConfig
from src.database import DatabaseManager
from src.services.faq_bot import FAQBotService
from src.services.gemini_client import GeminiClient, GeminiServiceError
from src.services.prompt_lab import PromptLabService
from src.utils.faq_loader import FAQLoaderError


st.set_page_config(
    page_title="Prompt Lab + FAQ Bot",
    page_icon="🧪",
    layout="wide",
)


def initialize_services() -> tuple[AppConfig, DatabaseManager, GeminiClient, PromptLabService, FAQBotService]:
    config = AppConfig.from_env()
    database = DatabaseManager(config.database_path)
    gemini_client = GeminiClient(
        api_key=config.gemini_api_key,
        model_name=config.gemini_model,
        request_timeout_seconds=config.request_timeout_seconds,
    )
    prompt_lab = PromptLabService(gemini_client=gemini_client, database=database)
    faq_bot = FAQBotService(
        gemini_client=gemini_client,
        database=database,
        faq_file_path=config.faq_file_path,
    )
    return config, database, gemini_client, prompt_lab, faq_bot


def initialize_session_state() -> None:
    st.session_state.setdefault("prompt_lab_history", [])
    st.session_state.setdefault("compare_all_results", [])
    st.session_state.setdefault("faq_messages", [])


def render_sidebar(config: AppConfig) -> None:
    with st.sidebar:
        st.header("Configuration")
        st.write(f"Model: `{config.gemini_model}`")
        st.write(f"Database: `{config.database_path}`")
        st.write(f"FAQ File: `{config.faq_file_path}`")
        st.write(f"Timeout: `{config.request_timeout_seconds}s`")
        st.caption(
            "Add your Gemini key to `.env` before running the app. "
            "This starter logs prompt runs and FAQ chat turns into SQLite."
        )


def render_prompt_lab(prompt_lab: PromptLabService) -> None:
    st.subheader("Prompt Playground")
    st.write("Experiment with prompt engineering techniques and track each run.")

    technique = st.selectbox(
        "Technique",
        options=prompt_lab.list_techniques(),
        index=0,
        help="Choose a prompting pattern to shape the final request sent to Gemini.",
    )
    user_input = st.text_area(
        "Input",
        height=180,
        placeholder="Paste your task, draft, or instruction here...",
    )

    col_a, col_b = st.columns(2)
    with col_a:
        temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=0.3, step=0.1)
    with col_b:
        max_output_tokens = st.slider("Max Output Tokens", min_value=128, max_value=2048, value=512, step=64)

    action_col_a, action_col_b = st.columns(2)
    with action_col_a:
        generate_clicked = st.button("Generate Output", type="primary", use_container_width=True)
    with action_col_b:
        compare_all_clicked = st.button("Compare All Techniques", use_container_width=True)

    if generate_clicked:
        if not user_input.strip():
            st.warning("Enter some input before generating output.")
        else:
            with st.spinner("Generating response from Gemini..."):
                try:
                    result = prompt_lab.run_prompt(
                        technique=technique,
                        user_input=user_input,
                        temperature=temperature,
                        max_output_tokens=max_output_tokens,
                    )
                    st.session_state["prompt_lab_history"].insert(0, result)
                    st.success("Response generated successfully.")
                except GeminiServiceError as exc:
                    st.error(str(exc))
                except Exception as exc:  # pragma: no cover - final UI guard
                    st.error(f"Unexpected error: {exc}")

    if compare_all_clicked:
        if not user_input.strip():
            st.warning("Enter some input before comparing techniques.")
        else:
            with st.spinner("Comparing all techniques..."):
                compare_results: list[dict[str, object]] = []
                for technique_name in prompt_lab.list_techniques():
                    try:
                        result = prompt_lab.run_prompt(
                            technique=technique_name,
                            user_input=user_input,
                            temperature=temperature,
                            max_output_tokens=max_output_tokens,
                        )
                        result["status"] = "Success"
                        compare_results.append(result)
                    except GeminiServiceError as exc:
                        compare_results.append(
                            {
                                "technique": technique_name,
                                "status": "Error",
                                "error": str(exc),
                                "response_text": "",
                                "latency_ms": 0,
                                "input_tokens": 0,
                                "output_tokens": 0,
                            }
                        )
                    except Exception as exc:  # pragma: no cover - final UI guard
                        compare_results.append(
                            {
                                "technique": technique_name,
                                "status": "Error",
                                "error": f"Unexpected error: {exc}",
                                "response_text": "",
                                "latency_ms": 0,
                                "input_tokens": 0,
                                "output_tokens": 0,
                            }
                        )

                st.session_state["compare_all_results"] = compare_results
                for result in reversed(compare_results):
                    if result.get("status") == "Success":
                        st.session_state["prompt_lab_history"].insert(0, result)

                success_count = len([row for row in compare_results if row.get("status") == "Success"])
                st.success(
                    f"Compared {len(compare_results)} techniques. Successful runs: {success_count}."
                )

    if st.session_state["prompt_lab_history"]:
        latest = st.session_state["prompt_lab_history"][0]
        st.markdown("### Latest Output")
        st.code(latest["response_text"], language="markdown")

        metric_a, metric_b, metric_c = st.columns(3)
        metric_a.metric("Latency (ms)", latest["latency_ms"])
        metric_b.metric("Input Tokens", latest["input_tokens"])
        metric_c.metric("Output Tokens", latest["output_tokens"])

        st.markdown("### Rate Latest Output (Quality)")
        selected_rating = st.select_slider(
            "Human quality score",
            options=[1, 2, 3, 4, 5],
            value=int(latest.get("user_rating") or 4),
            help="1 = poor quality, 5 = excellent quality",
            key=f"quality_rating_{latest.get('id', 'latest')}",
        )
        if st.button("Save Quality Rating", key=f"save_rating_{latest.get('id', 'latest')}"):
            run_id = latest.get("id")
            if run_id is not None:
                prompt_lab.rate_run(run_id=int(run_id), rating=int(selected_rating))
                st.session_state["prompt_lab_history"][0]["user_rating"] = int(selected_rating)
                st.success("Quality rating saved.")
            else:
                st.warning("Could not find run id for rating.")

        with st.expander("Recent Prompt Runs", expanded=False):
            for item in st.session_state["prompt_lab_history"][:10]:
                rating_text = item.get("user_rating", "N/A")
                st.markdown(
                    f"- **{item['technique']}** | {item['latency_ms']} ms | "
                    f"in: {item['input_tokens']} | out: {item['output_tokens']} | "
                    f"rating: {rating_text}"
                )

    st.markdown("### Technique Comparison")
    st.caption("Based on your stored prompt runs in SQLite.")
    comparison_rows = prompt_lab.get_comparison_metrics()
    if comparison_rows:
        st.dataframe(comparison_rows, hide_index=True, use_container_width=True)

        st.markdown("### Visual Comparison")
        st.caption("Simple charts to compare quality, speed, and token usage across techniques.")
        comparison_df = pd.DataFrame(comparison_rows)

        quality_df = comparison_df[comparison_df["Avg Quality Rating (1-5)"] != "N/A"].copy()
        if not quality_df.empty:
            quality_df["Avg Quality Rating (1-5)"] = quality_df["Avg Quality Rating (1-5)"].astype(float)
            st.markdown("#### Overall Score by Technique")
            st.bar_chart(quality_df, x="Technique", y="Avg Quality Rating (1-5)")
        else:
            st.info("Rate some runs to unlock the quality chart.")

        st.markdown("#### Speed by Technique")
        st.bar_chart(comparison_df, x="Technique", y="Avg Latency (ms)")

        st.markdown("#### Cost Proxy by Technique")
        st.bar_chart(comparison_df, x="Technique", y="Avg Total Tokens")
    else:
        st.info("No prompt runs available yet. Generate a few runs to compare techniques.")

    if st.session_state["compare_all_results"]:
        st.markdown("### Compare-All Run Results")
        compare_table = [
            {
                "Technique": row["technique"],
                "Status": row.get("status", "Success"),
                "Latency (ms)": row["latency_ms"],
                "Input Tokens": row["input_tokens"],
                "Output Tokens": row["output_tokens"],
            }
            for row in st.session_state["compare_all_results"]
        ]
        st.dataframe(compare_table, hide_index=True, use_container_width=True)

        with st.expander("Show Compare-All Outputs", expanded=False):
            for row in st.session_state["compare_all_results"]:
                st.markdown(f"#### {row['technique']} ({row.get('status', 'Success')})")
                if row.get("status") == "Error":
                    st.error(str(row.get("error", "Unknown error")))
                else:
                    st.code(str(row["response_text"]), language="markdown")


def render_faq_bot(faq_bot: FAQBotService) -> None:
    st.subheader("Stateful FAQ Bot")
    st.write(
        "This bot answers strictly from the local FAQ text file and says "
        "`I don't know` when the answer is not supported by the source."
    )

    if st.button("Reload FAQ File", use_container_width=False):
        try:
            faq_bot.reload_knowledge_base()
            st.success("FAQ file reloaded.")
        except FAQLoaderError as exc:
            st.error(str(exc))

    for message in st.session_state["faq_messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask a question based on the FAQ file...")
    if prompt:
        st.session_state["faq_messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                answer = faq_bot.answer_question(
                    question=prompt,
                    conversation_history=st.session_state["faq_messages"],
                )
                st.markdown(answer["response_text"])
                st.caption(
                    f"Latency: {answer['latency_ms']} ms | "
                    f"Input Tokens: {answer['input_tokens']} | "
                    f"Output Tokens: {answer['output_tokens']}"
                )
                st.session_state["faq_messages"].append(
                    {"role": "assistant", "content": answer["response_text"]}
                )
            except FAQLoaderError as exc:
                st.error(str(exc))
            except GeminiServiceError as exc:
                st.error(str(exc))
            except Exception as exc:  # pragma: no cover - final UI guard
                st.error(f"Unexpected error: {exc}")


def main() -> None:
    try:
        config, _database, _gemini_client, prompt_lab, faq_bot = initialize_services()
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    except FAQLoaderError as exc:
        st.error(str(exc))
        st.stop()

    initialize_session_state()
    render_sidebar(config)

    prompt_tab, faq_tab, checklist_tab = st.tabs(["Prompt Playground", "FAQ Assistant", "Code Review Checklist"])

    with prompt_tab:
        render_prompt_lab(prompt_lab)

    with faq_tab:
        render_faq_bot(faq_bot)

    with checklist_tab:
        st.subheader("Code Review Checklist")
        st.markdown(
            """
            - **Structure**: Keep UI, services, database, and config in separate modules.
            - **Naming**: Use descriptive names for functions, variables, database tables, and files.
            - **Error Handling**: Catch API timeouts and user-facing failures with clear messages.
            - **State**: Keep chat state in `st.session_state` and persistent logs in SQLite.
            - **Prompts**: Centralize prompt templates so they are easy to review and improve.
            - **Validation**: Check for empty input, missing API key, and missing FAQ file early.
            - **Observability**: Log latency and token usage for every model call.
            - **Security**: Store secrets in `.env`, not inside source code.
            """
        )


if __name__ == "__main__":
    main()
