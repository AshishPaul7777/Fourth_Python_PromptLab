from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(slots=True)
class AppConfig:
    gemini_api_key: str
    gemini_model: str
    database_path: str
    faq_file_path: str
    request_timeout_seconds: int

    @classmethod
    def from_env(cls) -> "AppConfig":
        load_dotenv()

        gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not gemini_api_key:
            raise ValueError(
                "Missing GEMINI_API_KEY. Create a `.env` file from `.env.example` and add your Gemini key."
            )

        return cls(
            gemini_api_key=gemini_api_key,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            database_path=os.getenv("DATABASE_PATH", "data/app.db"),
            faq_file_path=os.getenv("FAQ_FILE_PATH", "data/faq.txt"),
            request_timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        )
