# Capa de memoria para asistente conversacional

Sin dependencias (`python3 ejemplo.py`, `python3 test_memoria.py`).

## Arquitectura

```
memoria/
  working.py   # últimos N mensajes completos (deque FIFO)
  episodic.py  # resúmenes de conversaciones pasadas + retrieval TF-IDF
  semantic.py  # hechos del usuario (clave, valor, fecha, fuente, historial)
  manager.py   # orquesta ingesta + construye contexto bajo presupuesto
  utils.py     # estimate_tokens (~4 chars/token) + coseno TF-IDF con stopwords
```

## Política de presupuesto (`MemoryManager.build_context`)

Prioridad descendente, auditable en `ContextoMemoria.explicacion`:

1. **Semántica primero**: hechos vigentes, pocos tokens y alto valor. Siempre entran; si ni ellos caben, se truncan y se declara.
2. **Working**: últimos N mensajes completos. Si no caben todos, se recorta por el lado viejo (se conservan los más recientes) y se reporta `working (k/N)`.
3. **Episódica**: solo `top-k` con `score >= threshold`. Solo entra si queda budget; si no, se excluye explícitamente.

## Ejemplo pedido: corrección de hecho antiguo

```
Usuario: Vivo en Madrid      -> semántica: {residencia: Madrid}
Usuario: Me mudé a Barcelona -> contradicción: misma clave, valor distinto
Asistente: "Antes tenía registrado que tu ciudad de residencia era 'Madrid'
            (...). Lo actualizo a 'Barcelona'."
Estado: vigente=Barcelona, historial=[Madrid]
```

Ver `ejemplo.py` (secciones 1-5: ingesta, cierre de episodio, corrección,
retrieval episódico con score, y recorte por budget).
