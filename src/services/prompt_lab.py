from __future__ import annotations

import math
from src.database import DatabaseManager
from src.services.gemini_client import GeminiClient


class PromptLabService:
    def __init__(self, gemini_client: GeminiClient, database: DatabaseManager) -> None:
        self.gemini_client = gemini_client
        self.database = database
        self.techniques = {
            "Zero-Shot": self._zero_shot_prompt,
            "Role-Based": self._role_based_prompt,
            "Few-Shot": self._few_shot_prompt,
            "Chain-of-Thought": self._chain_of_thought_prompt,
            "Structured Output": self._structured_output_prompt,
        }

    def list_techniques(self) -> list[str]:
        return list(self.techniques.keys())

    def run_prompt(
        self,
        technique: str,
        user_input: str,
        temperature: float,
        max_output_tokens: int,
    ) -> dict[str, object]:
        prompt_builder = self.techniques[technique]
        prompt_text = prompt_builder(user_input)
        result = self.gemini_client.generate_content(
            prompt_text=prompt_text,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

        record = {
            "technique": technique,
            "user_input": user_input,
            "prompt_text": result.prompt_text,
            "response_text": result.response_text,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "latency_ms": result.latency_ms,
            "user_rating": None,
        }
        run_id = self.database.insert_prompt_run(record)
        record["id"] = run_id
        return record

    def rate_run(self, run_id: int, rating: int) -> None:
        self.database.update_prompt_run_rating(run_id=run_id, rating=rating)

    def get_comparison_metrics(self) -> list[dict[str, object]]:
        all_runs = self.database.fetch_prompt_runs()
        if not all_runs:
            return []

        grouped: dict[str, list[dict[str, object]]] = {}
        for run in all_runs:
            grouped.setdefault(str(run["technique"]), []).append(run)

        comparison_rows: list[dict[str, object]] = []
        for technique, runs in grouped.items():
            latencies = [int(run["latency_ms"]) for run in runs]
            input_tokens = [int(run["input_tokens"]) for run in runs]
            output_tokens = [int(run["output_tokens"]) for run in runs]
            total_tokens = [in_tok + out_tok for in_tok, out_tok in zip(input_tokens, output_tokens)]
            rated_values = [int(run["user_rating"]) for run in runs if run["user_rating"] is not None]

            p95_latency = self._percentile(latencies, percentile=0.95)
            avg_latency = int(sum(latencies) / len(latencies))
            avg_total_tokens = int(sum(total_tokens) / len(total_tokens))
            avg_output_tokens = int(sum(output_tokens) / len(output_tokens))
            avg_tps = self._avg_output_tokens_per_second(runs)
            avg_rating = round(sum(rated_values) / len(rated_values), 2) if rated_values else "N/A"

            comparison_rows.append(
                {
                    "Technique": technique,
                    "Runs": len(runs),
                    "Avg Latency (ms)": avg_latency,
                    "P95 Latency (ms)": p95_latency,
                    "Avg Total Tokens": avg_total_tokens,
                    "Avg Output Tokens": avg_output_tokens,
                    "Output Tokens / Sec": avg_tps,
                    "Avg Quality Rating (1-5)": avg_rating,
                    "Rated Runs": len(rated_values),
                }
            )

        comparison_rows.sort(
            key=lambda row: (
                -1 if row["Avg Quality Rating (1-5)"] == "N/A" else float(row["Avg Quality Rating (1-5)"]),
                -int(row["Runs"]),
            ),
            reverse=True,
        )
        return comparison_rows

    @staticmethod
    def _percentile(values: list[int], percentile: float) -> int:
        sorted_values = sorted(values)
        index = max(0, min(len(sorted_values) - 1, math.ceil(len(sorted_values) * percentile) - 1))
        return sorted_values[index]

    @staticmethod
    def _avg_output_tokens_per_second(runs: list[dict[str, object]]) -> float:
        samples: list[float] = []
        for run in runs:
            latency_ms = max(1, int(run["latency_ms"]))
            output_tokens = int(run["output_tokens"])
            samples.append(round(output_tokens / (latency_ms / 1000), 2))
        return round(sum(samples) / len(samples), 2)

    @staticmethod
    def _zero_shot_prompt(user_input: str) -> str:
        return f"Answer the following user request clearly and directly:\n\n{user_input}"

    @staticmethod
    def _role_based_prompt(user_input: str) -> str:
        return (
            "You are a senior product analyst. Provide a concise, practical answer with:\n"
            "1. Main recommendation\n"
            "2. Risks\n"
            "3. Next steps\n\n"
            f"User request:\n{user_input}"
        )

    @staticmethod
    def _few_shot_prompt(user_input: str) -> str:
        return (
            "Follow the style shown in the examples.\n\n"
            "Example 1\n"
            "Input: Summarize why code reviews matter.\n"
            "Output: Code reviews improve quality, catch defects early, and spread knowledge across the team.\n\n"
            "Example 2\n"
            "Input: Explain why monitoring matters.\n"
            "Output: Monitoring helps teams detect failures fast, understand system health, and improve reliability.\n\n"
            f"Input: {user_input}\n"
            "Output:"
        )

    @staticmethod
    def _chain_of_thought_prompt(user_input: str) -> str:
        return (
            "Think through the problem step by step and provide:\n"
            "1. Brief reasoning steps\n"
            "2. Final answer\n\n"
            f"User request:\n{user_input}"
        )

    @staticmethod
    def _structured_output_prompt(user_input: str) -> str:
        return (
            "Answer the user request in valid JSON with the keys "
            '`summary`, `action_items`, and `risks`.\n\n'
            f"User request:\n{user_input}"
        )
