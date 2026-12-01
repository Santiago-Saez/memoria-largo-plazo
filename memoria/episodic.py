"""Memoria episódica: resúmenes de conversaciones pasadas recuperables por similitud."""
from dataclasses import dataclass, field
from datetime import datetime

from .utils import tfidf_cosine


@dataclass
class Episodio:
    id: str
    resumen: str
    fecha: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    detalle: str = ""  # ej. mensajes originales o contexto extra


class EpisodicMemory:
    """Guarda resúmenes y los recupera por similitud TF-IDF con el mensaje actual."""

    def __init__(self):
        self._episodios: list[Episodio] = []
        self._counter = 0

    def add_episode(self, resumen: str, detalle: str = "", fecha: str | None = None) -> Episodio:
        self._counter += 1
        ep = Episodio(
            id=f"ep-{self._counter}",
            resumen=resumen,
            fecha=fecha or datetime.now().isoformat(timespec="seconds"),
            detalle=detalle,
        )
        self._episodios.append(ep)
        return ep

    def retrieve(self, query: str, top_k: int = 2, threshold: float = 0.05) -> list[tuple[Episodio, float]]:
        """Devuelve [(episodio, score)] ordenados por score desc, filtrados por threshold."""
        if not self._episodios or not query.strip():
            return []
        docs = [f"{e.resumen} {e.detalle}" for e in self._episodios]
        scores = tfidf_cosine(query, docs)
        ranked = sorted(zip(self._episodios, scores), key=lambda x: x[1], reverse=True)
        return [(ep, s) for ep, s in ranked[:top_k] if s >= threshold]

    def __len__(self) -> int:
        return len(self._episodios)
