"""Utilidades: conteo de tokens y similitud textual (sin dependencias)."""
import math
import re
from collections import Counter

_TOKEN_RE = re.compile(r"[a-záéíóúñü0-9]+", re.IGNORECASE)

# Stopwords mínimas en español para que la similitud episódica
# no se dispare por palabras funcionales ("qué", "de", "me", ...).
_STOPWORDS = frozenset("""
de la el en y a los del se las por un para con no una su al lo como mas más
pero sus le ya o este esta estos estas eso ese esa aquel aquello que qué
quien quién cuál cuáles cuánto cuánta cuándo dónde cómo sí si mi mis
tu tus su sus nuestro nuestra nuestros nuestras me te se nos os les
yo tú usted nosotros vosotros ellos ellas ello esto esto eso aquel
es son fue fueron era eran estoy está están estoy hay tiene tienen
tengo tienes muy poco mucho tan tanto también tampoco aquí allí ahí
ahora antes después luego entonces pues porque pues ni sin sobre
entre hasta desde durante contra hacia dónde adónde que del al
""".split())


def tokenize(text: str) -> list[str]:
    tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
    return [t for t in tokens if t not in _STOPWORDS]


def estimate_tokens(text: str) -> int:
    """Estimación barata de tokens: ~4 chars por token en español/inglés.

    Suficiente para presupuestar sin depender de tiktoken.
    Mínimo 1 token por texto no vacío.
    """
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def tfidf_cosine(query: str, docs: list[str]) -> list[float]:
    """Coseno TF-IDF entre query y cada doc. Devuelve lista de scores."""
    tokenized_docs = [tokenize(d) for d in docs]
    tokenized_q = tokenize(query)
    if not tokenized_q or not docs:
        return [0.0] * len(docs)

    # IDF sobre el corpus (docs + query para evitar división por cero)
    all_docs = tokenized_docs + [tokenized_q]
    df: Counter = Counter()
    for d in all_docs:
        for term in set(d):
            df[term] += 1
    n = len(all_docs)
    idf = {t: math.log((1 + n) / (1 + f)) + 1.0 for t, f in df.items()}

    def vec(tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        total = len(tokens) or 1
        return {t: (c / total) * idf.get(t, 1.0) for t, c in tf.items()}

    qv = vec(tokenized_q)
    qnorm = math.sqrt(sum(v * v for v in qv.values())) or 1.0

    scores = []
    for tokens in tokenized_docs:
        dv = vec(tokens)
        dnorm = math.sqrt(sum(v * v for v in dv.values())) or 1.0
        dot = sum(qv.get(t, 0.0) * w for t, w in dv.items())
        scores.append(dot / (qnorm * dnorm))
    return scores
