"""Checks rápidos de la capa de memoria (stdlib, sin pytest)."""
from memoria import MemoryManager


def test_working_ultimos_n():
    m = MemoryManager(working_n=2)
    m.add_message("user", "hola")
    m.add_message("user", "qué tal")
    m.add_message("user", "adiós")
    assert len(m.working.get_last()) == 2
    assert m.working.get_last()[0].content == "qué tal"


def test_semantica_corrige_contradiccion():
    m = MemoryManager()
    m.add_message("user", "Vivo en Madrid")
    assert m.semantic.get("residencia").valor == "Madrid"
    m.add_message("user", "Me mudé a Barcelona")
    h = m.semantic.get("residencia")
    assert h.valor == "Barcelona", h
    assert h.historial[0]["valor"] == "Madrid"


def test_episodica_recupera_por_similitud():
    m = MemoryManager()
    m.episodic.add_episode("Salía a correr en El Retiro", detalle="correr Retiro")
    m.episodic.add_episode("Receta de paella valenciana", detalle="cocina arroz")
    res = m.episodic.retrieve("¿dónde salía a correr?")
    assert res and res[0][0].resumen.startswith("Salía a correr"), res


def test_presupuesto_recorta_working():
    m = MemoryManager(working_n=10, token_budget=80)
    for i in range(10):
        m.add_message("user", f"mensaje número {i} con algo de texto de relleno para gastar tokens")
    ctx = m.build_context("hola")
    assert ctx.detalle["working_incluidos"] < 10, ctx.detalle
    assert "working" in ctx.explicacion


if __name__ == "__main__":
    test_working_ultimos_n()
    test_semantica_corrige_contradiccion()
    test_episodica_recupera_por_similitud()
    test_presupuesto_recorta_working()
    print("OK: 4/4 tests pasan")
