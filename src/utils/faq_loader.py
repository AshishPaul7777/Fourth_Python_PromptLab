from __future__ import annotations

from pathlib import Path


class FAQLoaderError(Exception):
    """Raised when the FAQ source file cannot be loaded."""


class FAQLoader:
    def __init__(self, faq_file_path: str) -> None:
        self.faq_file_path = Path(faq_file_path)

    def load(self) -> list[str]:
        if not self.faq_file_path.exists():
            raise FAQLoaderError(
                f"FAQ file not found at `{self.faq_file_path}`. Create it or update FAQ_FILE_PATH in `.env`."
            )

        content = self.faq_file_path.read_text(encoding="utf-8").strip()
        if not content:
            raise FAQLoaderError("FAQ file is empty. Add at least one FAQ block and reload the file.")

        blocks = [block.strip() for block in content.split("\n\n") if block.strip()]
        return blocks
