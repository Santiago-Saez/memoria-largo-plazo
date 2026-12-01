"""Orquestador: decide qué memorias entran en el contexto bajo un presupuesto de tokens."""
from dataclasses import dataclass

from .working import WorkingMemory, Mensaje
from .episodic import EpisodicMemory
from .semantic import MemoriaSemantica
from .utils import estimate_tokens


@dataclass
class ContextoMemoria:
    prompt_contexto: str
    explicacion: str
    tokens_estimados: int
    detalle: dict


class MemoryManager:
    """Política de presupuesto (prioridad descendente):

    1. Hechos semánticos vigentes (pocos tokens, alto valor, siempre entran primero).
    2. Memoria de trabajo (últimos N mensajes completos, recencia; se recorta por el final si falta budget).
    3. Memoria episódica (solo top-k con score >= threshold; se añade si queda budget).

    Si algo no cabe, se excluye y se declara en la explicación (auditable).
    """

    def __init__(
        self,
        working_n: int = 6,
        token_budget: int = 1200,
        episodic_top_k: int = 2,
        episodic_threshold: float = 0.05,
    ):
        self.working = WorkingMemory(max_messages=working_n)
        self.episodic = EpisodicMemory()
        self.semantic = MemoriaSemantica()
        self.token_budget = token_budget
        self.episodic_top_k = episodic_top_k
        self.episodic_threshold = episodic_threshold
        self._msg_counter = 0

    # -- ingesta ---------------------------------------------------------
    def add_message(self, role: str, content: str, fecha: str | None = None) -> dict:
        """Guarda en working memory y, si es del usuario, extrae hechos semánticos."""
        self._msg_counter += 1
        msg_id = f"msg-{self._msg_counter}"
        self.working.add(role, content)
        eventos = []
        if role == "user":
            import datetime as _dt
            fecha = fecha or _dt.datetime.now().isoformat(timespec="seconds")
            eventos = self.semantic.procesar_texto(content, fecha=fecha, fuente=f"{msg_id}: {content[:60]!r}")
        return {"msg_id": msg_id, "eventos_semanticos": eventos}

    def close_episode(self, resumen: str, detalle: str = ""):
        """Archiva la conversación actual como episodio y vacía working memory."""
        ep = self.episodic.add_episode(resumen, detalle)
        self.working.clear()
        return ep

    # -- construcción de contexto ----------------------------------------
    def build_context(self, current_message: str) -> ContextoMemoria:
        sem = self.semantic.todos()
        sem_str = "\n".join(h.to_context_str() for h in sem) or "(sin hechos)"
        episodios = self.episodic.retrieve(
            current_message, top_k=self.episodic_top_k, threshold=self.episodic_threshold
        )
        working_msgs = self.working.get_last()

        bloques: list[tuple[str, str]] = []  # (nombre, texto)
        bloques.append(("HECHOS_SEMANTICOS", f"[Hechos sobre el usuario]\n{sem_str}"))

        def fmt_msgs(msgs: list[Mensaje]) -> str:
            return "\n".join(f"{m.role}: {m.content}" for m in msgs)

        # Working: intenta meter todos; si no cabe, recorta dejando los más recientes.
        candidatos_working = [working_msgs]
        if working_msgs:
            # genera versiones recortadas: todos, luego quita los más viejos
            for i in range(1, len(working_msgs)):
                candidatos_working.append(working_msgs[i:])

        usados: list[str] = []
        excluidos: list[str] = []
        total = 0
        prompt_parts: list[str] = []

        def cabe(texto: str) -> bool:
            return total + estimate_tokens(texto) <= self.token_budget

        # 1. Semántica (prioritaria: si ni esto cabe, truncamos hechos)
        sem_bloque = bloques[0][1]
        if cabe(sem_bloque):
            prompt_parts.append(sem_bloque)
            total += estimate_tokens(sem_bloque)
            usados.append(f"semántica ({len(sem)} hechos)")
        else:
            excluidos.append("semántica parcialmente (presupuesto insuficiente)")
            sem_bloque = sem_bloque[: self.token_budget * 4]
            prompt_parts.append(sem_bloque)
            total += estimate_tokens(sem_bloque)

        # 2. Working memory (la versión más larga que quepa)
        working_elegidos: list[Mensaje] = []
        if working_msgs:
            for cand in candidatos_working:
                txt = "[Conversación reciente]\n" + fmt_msgs(cand)
                if cabe(txt):
                    working_elegidos = cand
                    prompt_parts.append(txt)
                    total += estimate_tokens(txt)
                    usados.append(f"working ({len(cand)}/{len(working_msgs)} mensajes)")
                    break
            else:
                excluidos.append(f"working (0/{len(working_msgs)} mensajes: sin budget)")
        else:
            usados.append("working (vacía)")

        # 3. Episódica (solo si queda budget)
        epis_incluidos = []
        for ep, score in episodios:
            txt = f"[Episodio {ep.id} {ep.fecha} score={score:.2f}]\n{ep.resumen}"
            if cabe(txt):
                prompt_parts.append(txt)
                total += estimate_tokens(txt)
                epis_incluidos.append(ep.id)
            else:
                excluidos.append(f"episodio {ep.id} (score={score:.2f}: sin budget)")
        if epis_incluidos:
            usados.append(f"episódica ({', '.join(epis_incluidos)})")
        elif episodios:
            pass  # ya quedó registrado en excluidos
        else:
            usados.append("episódica (ningún episodio supera el umbral)")

        explicacion = (
            f"Política de presupuesto: budget={self.token_budget} tokens, gasto={total}. "
            f"Prioridad: 1) hechos semánticos vigentes > 2) working (recencia, últimos N) > 3) episódica (top-{self.episodic_top_k} "
            f"si score>={self.episodic_threshold}). "
            f"Incluido: {'; '.join(usados)}. "
            + (f"Excluido por budget/umbral: {'; '.join(excluidos)}." if excluidos else "Nada excluido.")
        )
        return ContextoMemoria(
            prompt_contexto="\n\n".join(prompt_parts),
            explicacion=explicacion,
            tokens_estimados=total,
            detalle={
                "working_incluidos": len(working_elegidos),
                "episodios_recuperados": [(e.id, round(s, 3)) for e, s in episodios],
                "episodios_incluidos": epis_incluidos,
                "hechos": len(sem),
            },
        )
