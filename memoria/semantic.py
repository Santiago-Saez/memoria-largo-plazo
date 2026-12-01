"""Memoria semántica: hechos sobre el usuario con fecha, fuente y actualización por contradicción."""
import re
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Hecho:
    clave: str        # ej. "residencia", "mascota_nombre", "preferencia_cafe"
    atributo: str     # etiqueta legible, ej. "Ciudad de residencia"
    valor: str        # ej. "Madrid"
    fecha: str        # ISO date de cuando se aprendió/actualizó
    fuente: str       # ej. "msg-3: 'Vivo en Madrid'"
    historial: list[dict] = field(default_factory=list)  # valores anteriores {valor, fecha, fuente}

    def to_context_str(self) -> str:
        return f"- {self.atributo}: {self.valor} (desde {self.fecha}; fuente: {self.fuente})"


def _norm(v: str) -> str:
    return re.sub(r"\s+", " ", v.strip().lower().rstrip("."))


# Palabras donde casi seguro termina un nombre/ciudad ("y", "porque", "el mes pasado", ...).
_STOP_VALOR = {
    "y", "e", "porque", "pues", "pero", "con", "para", "por", "que",
    "el", "la", "los", "las", "un", "una", "en", "de", "hace",
    "hasta", "desde", "durante", "como", "muy", "más", "mas",
}


def limpiar_valor(valor: str, max_palabras: int = 3) -> str:
    """Recorta capturas greedy: corta en stopwords/temporales y limita a N palabras."""
    palabras = valor.strip().rstrip(".,;!").split()
    out: list[str] = []
    for w in palabras:
        if w.lower() in _STOP_VALOR:
            break
        out.append(w)
        if len(out) >= max_palabras:
            break
    return " ".join(out).rstrip(".,;!")


# Patrones de extracción (orden importa: primero los más específicos).
PATRONES: list[tuple[str, str, re.Pattern]] = [
    ("residencia", "Ciudad de residencia",
     re.compile(r"vivo en ([a-záéíóúñü][a-záéíóúñü\s\-]+)", re.IGNORECASE)),
    ("residencia", "Ciudad de residencia",
     re.compile(r"me mud[ée] a ([a-záéíóúñü][a-záéíóúñü\s\-]+)", re.IGNORECASE)),
    ("residencia", "Ciudad de residencia",
     re.compile(r"soy de ([a-záéíóúñü][a-záéíóúñü\s\-]+)", re.IGNORECASE)),
    ("nombre", "Nombre del usuario",
     re.compile(r"me llamo ([a-záéíóúñü][a-záéíóúñü\s\-]+)", re.IGNORECASE)),
    ("mascota_nombre", "Nombre de la mascota",
     re.compile(r"mi (?:perro|gato|mascota) se llama ([a-záéíóúñü][a-záéíóúñü\s\-]+)", re.IGNORECASE)),
    ("preferencia_cafe", "Preferencia de café",
     re.compile(r"caf[ée]\s+(?:solo|con leche|cortado|descafeinado|capuchino|expreso|expresso|americano)", re.IGNORECASE)),
    ("profesion", "Profesión",
     re.compile(r"trabajo como ([a-záéíóúñü][a-záéíóúñü\s\-]+)", re.IGNORECASE)),
    ("profesion", "Profesión",
     re.compile(r"soy ([a-záéíóúñü][a-záéíóúñü\s\-]+)", re.IGNORECASE)),
]


def extraer_hechos(texto: str, fecha: str | None = None, fuente: str = "") -> list[Hecho]:
    """Extracción basada en reglas. Devuelve hechos candidatos del texto."""
    fecha = fecha or datetime.now().isoformat(timespec="seconds")
    hechos: list[Hecho] = []
    for clave, atributo, patron in PATRONES:
        for m in patron.finditer(texto):
            # Si el patrón tiene grupo 1, ese es el valor; si no, el match completo.
            try:
                valor = m.group(1).strip() if m.lastindex else m.group(0).strip()
            except IndexError:
                valor = m.group(0).strip()
            valor = limpiar_valor(valor)
            if not valor:
                continue
            # Capitaliza valores tipo nombre/ciudad para legibilidad.
            if clave in ("residencia", "nombre", "mascota_nombre", "profesion"):
                valor = " ".join(w.capitalize() for w in valor.split())
            hechos.append(Hecho(clave=clave, atributo=atributo, valor=valor, fecha=fecha, fuente=fuente))
    return hechos


class MemoriaSemantica:
    """Diccionario clave -> Hecho vigente, con historial de contradicciones."""

    def __init__(self):
        self._hechos: dict[str, Hecho] = {}

    def add_or_update(self, hecho: Hecho) -> dict:
        """Inserta o actualiza. Si la clave existe con valor distinto => contradicción.

        Devuelve evento: {"tipo": "nuevo"|"sin_cambio"|"actualizado",
                          "clave":..., "anterior":..., "nuevo":...}
        """
        actual = self._hechos.get(hecho.clave)
        if actual is None:
            self._hechos[hecho.clave] = hecho
            return {"tipo": "nuevo", "clave": hecho.clave, "anterior": None, "nuevo": hecho}

        if _norm(actual.valor) == _norm(hecho.valor):
            # Mismo valor: refresca fecha/fuente pero no es contradicción.
            actual.fecha = hecho.fecha
            actual.fuente = hecho.fuente
            return {"tipo": "sin_cambio", "clave": hecho.clave, "anterior": actual, "nuevo": actual}

        # Contradicción: archiva el valor viejo en historial y sustituye.
        anterior_snapshot = {"valor": actual.valor, "fecha": actual.fecha, "fuente": actual.fuente}
        actual.historial.append(anterior_snapshot)
        actualizado = Hecho(
            clave=actual.clave,
            atributo=actual.atributo,
            valor=hecho.valor,
            fecha=hecho.fecha,
            fuente=hecho.fuente,
            historial=actual.historial,
        )
        self._hechos[hecho.clave] = actualizado
        return {"tipo": "actualizado", "clave": hecho.clave, "anterior": anterior_snapshot, "nuevo": actualizado}

    def procesar_texto(self, texto: str, fecha: str | None = None, fuente: str = "") -> list[dict]:
        """Extrae hechos de un mensaje y los integra. Devuelve lista de eventos."""
        fecha = fecha or datetime.now().isoformat(timespec="seconds")
        return [self.add_or_update(h) for h in extraer_hechos(texto, fecha=fecha, fuente=fuente)]

    def todos(self) -> list[Hecho]:
        return list(self._hechos.values())

    def get(self, clave: str) -> Hecho | None:
        return self._hechos.get(clave)
