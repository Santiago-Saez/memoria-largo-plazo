"""Ejemplo: el asistente corrige un hecho antiguo con uno nuevo + uso de las 3 memorias."""
from memoria import MemoryManager


def simular_respuesta_asistente(user_msg: str, mgr: MemoryManager) -> str:
    """Asistente ficticio: usa eventos semánticos para corregir hechos en su respuesta."""
    ultimo = mgr.add_message("user", user_msg)
    ctx = mgr.build_context(user_msg)

    correcciones = []
    for ev in ultimo["eventos_semanticos"]:
        if ev["tipo"] == "actualizado":
            ant = ev["anterior"]
            nuevo = ev["nuevo"]
            correcciones.append(
                f"Antes tenía registrado que tu {nuevo.atributo.lower()} era "
                f"'{ant['valor']}' ({ant['fecha']}, fuente {ant['fuente']}). "
                f"Lo actualizo a '{nuevo.valor}'."
            )
    if correcciones:
        respuesta = " ".join(correcciones) + " ¡Anotado!"
    elif any(ev["tipo"] == "nuevo" for ev in ultimo["eventos_semanticos"]):
        respuesta = "¡Anotado! Lo recordaré para la próxima."
    else:
        # Sin hecho nuevo: intenta apoyarse en episódica si se recuperó algo.
        rec = ctx.detalle["episodios_incluidos"]
        if rec:
            respuesta = f"Recuerdo algo parecido de {', '.join(rec)}. ¿Seguimos por ahí?"
        else:
            respuesta = "Entendido, sigamos."
    mgr.add_message("assistant", respuesta)
    return respuesta, ctx


def main():
    mgr = MemoryManager(working_n=4, token_budget=600, episodic_top_k=2)

    print("=== 1. Hecho inicial ===")
    r, ctx = simular_respuesta_asistente("Hola, me llamo Lucía y vivo en Madrid.", mgr)
    print("Asistente:", r)

    print("\n=== 2. Cierro episodio 1 (se archiva como resumen episódico) ===")
    mgr.close_episode(
        "Lucía vive en Madrid. Salía a correr en El Retiro.",
        detalle="correr Retiro Madrid running",
    )

    print("\n=== 3. Hecho contradictorio: corrección ===")
    r, ctx = simular_respuesta_asistente("¡Me mudé a Barcelona el mes pasado!", mgr)
    print("Asistente:", r)
    print("\n--- Memoria semántica vigente ---")
    for h in mgr.semantic.todos():
        print(h.to_context_str(), "| historial:", h.historial)

    print("\n=== 4. Recuperación episódica por similitud ===")
    r, ctx = simular_respuesta_asistente("¿Recuerdas dónde salía a correr?", mgr)
    print("Asistente:", r)
    print("Recuperados:", ctx.detalle["episodios_recuperados"])

    print("\n=== 5. Presupuesto de tokens: qué entra y por qué ===")
    # Lleno working memory para forzar recorte
    for m in ["Hoy cociné paella.", "Mi perro se llama Toby.", "Trabajo como diseñadora."]:
        simular_respuesta_asistente(m, mgr)
    # Presupuesto estrecho a propósito para mostrar la política de exclusión
    mgr.token_budget = 150
    ctx = mgr.build_context("¿Qué recuerdas de mí?")
    print(ctx.prompt_contexto)
    print("\n>>>", ctx.explicacion)
    print(">>> tokens estimados:", ctx.tokens_estimados)


if __name__ == "__main__":
    main()
