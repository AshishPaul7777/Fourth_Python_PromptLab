from __future__ import annotations

from dataclasses import dataclass

from src.database import DatabaseManager
from src.services.gemini_client import GeminiClient
from src.utils.faq_loader import FAQLoader, FAQLoaderError


@dataclass(slots=True)
class FAQMatch:
    text: str
    score: int


class FAQBotService:
    def __init__(self, gemini_client: GeminiClient, database: DatabaseManager, faq_file_path: str) -> None:
        self.gemini_client = gemini_client
        self.database = database
        self.loader = FAQLoader(faq_file_path)
        self.faq_file_path = faq_file_path
        self.knowledge_base = self.loader.load()

    def reload_knowledge_base(self) -> None:
        self.knowledge_base = self.loader.load()

    def answer_question(
        self,
        question: str,
        conversation_history: list[dict[str, str]],
    ) -> dict[str, object]:
        if not self.knowledge_base:
            raise FAQLoaderError("FAQ knowledge base is empty. Add content to the FAQ file and reload it.")

        match = self._best_match(question)
        if match.score == 0:
            record = {
                "question": question,
                "response_text": "I don't know based on the current FAQ file.",
                "source_excerpt": "",
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_ms": 0,
            }
            self.database.insert_faq_message(record)
            return record

        prompt_text = self._build_prompt(
            question=question,
            source_excerpt=match.text,
            conversation_history=conversation_history,
        )
        result = self.gemini_client.generate_content(prompt_text=prompt_text, temperature=0.2, max_output_tokens=300)

        response_text = result.response_text
        if "i don't know" not in response_text.lower() and not self._answer_supported(response_text, match.text):
            response_text = "I don't know based on the current FAQ file."

        record = {
            "question": question,
            "response_text": response_text,
            "source_excerpt": match.text,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "latency_ms": result.latency_ms,
        }
        self.database.insert_faq_message(record)
        return record

    def _best_match(self, question: str) -> FAQMatch:
        question_terms = self._normalize(question).split()
        best_text = ""
        best_score = 0

        for entry in self.knowledge_base:
            haystack = self._normalize(entry)
            score = sum(1 for term in question_terms if term in haystack)
            if score > best_score:
                best_text = entry
                best_score = score

        return FAQMatch(text=best_text, score=best_score)

    @staticmethod
    def _normalize(text: str) -> str:
        return " ".join(text.lower().replace("?", " ").replace(",", " ").split())

    @staticmethod
    def _build_prompt(
        question: str,
        source_excerpt: str,
        conversation_history: list[dict[str, str]],
    ) -> str:
        recent_history = "\n".join(
            f"{item['role'].upper()}: {item['content']}" for item in conversation_history[-6:]
        )
        return (
            "You are an FAQ assistant. Answer only from the provided FAQ source.\n"
            "If the answer is not clearly supported by the source, respond with exactly: "
            "\"I don't know based on the current FAQ file.\"\n\n"
            f"Conversation history:\n{recent_history}\n\n"
            f"FAQ source:\n{source_excerpt}\n\n"
            f"Question:\n{question}"
        )

    @staticmethod
    def _answer_supported(response_text: str, source_excerpt: str) -> bool:
        response_terms = set(FAQBotService._normalize(response_text).split())
        source_terms = set(FAQBotService._normalize(source_excerpt).split())
        overlap = response_terms.intersection(source_terms)
        return len(overlap) >= 2
