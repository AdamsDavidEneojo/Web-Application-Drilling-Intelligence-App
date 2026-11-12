"""Section-aware local retrieval for the drilling knowledge copilot."""
from dataclasses import dataclass
from math import ceil
from pathlib import Path
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@dataclass(frozen=True)
class Chunk:
    text: str
    source: str
    section: str


# Expand only recognized drilling terms so matching remains precise while
# accepting common abbreviations and field names used by the application.
_TERM_GROUPS = (
    ("rop", "rate of penetration", "penetration rate", "drilling speed"),
    ("wob", "weight on bit", "bit load"),
    ("rpm", "rotary speed", "revolutions per minute"),
    ("mud", "drilling fluid", "drilling mud"),
    ("torque", "rotational force"),
    ("standpipe pressure", "spp"),
    ("ad rop sp", "auto driller rop setpoint", "automated driller rate of penetration setpoint"),
    ("ad torque sp", "auto driller torque setpoint", "torque setpoint"),
    ("accum trip in", "trip in accumulator"),
    ("total gas", "drilling gas reading"),
    ("hook load", "hookload"),
)


def _normalize_terms(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


class KnowledgeBase:
    """Index Markdown sections with word and character TF-IDF retrieval."""

    def __init__(self, knowledge_dir: Path, chunk_words: int = 180, overlap_words: int = 30):
        if chunk_words < 1 or overlap_words < 0 or overlap_words >= chunk_words:
            raise ValueError("chunk_words must be positive and overlap_words must be smaller than chunk_words")
        self.chunks = self._load_chunks(knowledge_dir, chunk_words, overlap_words)
        indexed_text = [f"{chunk.section}. {chunk.text}" for chunk in self.chunks]
        if indexed_text:
            self.word_vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
            self.word_matrix = self.word_vectorizer.fit_transform(indexed_text)
            self.char_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
            self.char_matrix = self.char_vectorizer.fit_transform(indexed_text)
        else:
            self.word_vectorizer = self.word_matrix = None
            self.char_vectorizer = self.char_matrix = None

    @staticmethod
    def _split_long_paragraph(text: str, chunk_words: int, overlap_words: int) -> list[str]:
        words = text.split()
        if len(words) <= chunk_words:
            return [text]
        step = chunk_words - overlap_words
        return [" ".join(words[start : start + chunk_words]) for start in range(0, len(words), step)]

    @classmethod
    def _load_chunks(cls, directory: Path, chunk_words: int, overlap_words: int) -> list[Chunk]:
        chunks: list[Chunk] = []
        for path in sorted(directory.glob("*.md")):
            section = path.stem.replace("-", " ").replace("_", " ").title()
            paragraph: list[str] = []

            def flush_paragraph() -> None:
                body = " ".join(part.strip() for part in paragraph if part.strip())
                paragraph.clear()
                if body:
                    chunks.extend(
                        Chunk(text=text, source=path.name, section=section)
                        for text in cls._split_long_paragraph(body, chunk_words, overlap_words)
                    )

            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("#"):
                    flush_paragraph()
                    section = stripped.lstrip("#").strip() or section
                elif not stripped:
                    flush_paragraph()
                else:
                    paragraph.append(stripped)
            flush_paragraph()
        return chunks

    @staticmethod
    def _expand_question(question: str) -> str:
        normalized_question = f" {_normalize_terms(question)} "
        additions: list[str] = []
        for terms in _TERM_GROUPS:
            normalized_terms = [_normalize_terms(term) for term in terms]
            if any(f" {term} " in normalized_question for term in normalized_terms):
                additions.extend(term for term in terms if _normalize_terms(term) not in normalized_question)
        return f"{question} {' '.join(additions)}" if additions else question

    def search(self, question: str, limit: int = 4) -> list[dict]:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        if not self.chunks or self.word_matrix is None or not question.strip():
            return []

        expanded_question = self._expand_question(question)
        word_scores = cosine_similarity(
            self.word_vectorizer.transform([expanded_question]), self.word_matrix
        ).ravel()
        char_scores = cosine_similarity(
            self.char_vectorizer.transform([question]), self.char_matrix
        ).ravel()
        combined_scores = 0.85 * word_scores + 0.15 * char_scores

        # Character matches can rescue minor spelling/format variants, but
        # require a stronger score when no meaningful word match exists.
        candidates = [
            index for index, (word_score, char_score) in enumerate(zip(word_scores, char_scores))
            if word_score >= 0.04 or char_score >= 0.22
        ]
        ranked = sorted(candidates, key=lambda index: (-combined_scores[index], index))
        if not ranked:
            return []

        source_count = len({self.chunks[index].source for index in ranked})
        per_source_limit = max(1, ceil(limit / min(source_count, limit)))
        selected: list[int] = []
        source_usage: dict[str, int] = {}
        for index in ranked:
            source = self.chunks[index].source
            if source_usage.get(source, 0) >= per_source_limit:
                continue
            selected.append(index)
            source_usage[source] = source_usage.get(source, 0) + 1
            if len(selected) == limit:
                break
        if len(selected) < limit:
            selected_set = set(selected)
            selected.extend(index for index in ranked if index not in selected_set and len(selected) < limit)

        return [
            {
                "text": self.chunks[index].text,
                "source": self.chunks[index].source,
                "section": self.chunks[index].section,
                "score": round(float(combined_scores[index]), 4),
            }
            for index in selected
        ]
