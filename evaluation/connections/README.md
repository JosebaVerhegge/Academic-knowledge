# Evaluación de conexiones desde una selección

Este protocolo corresponde a E0/E1 de [Experiencia de investigación](../../docs/EXPERIENCIA_INVESTIGACION.md). Distingue el funcionamiento técnico de la utilidad científica. Los PDF, selecciones, juicios y resultados se conservan en `evaluation/private/connections/`, fuera de Git.

## Preparar sin consultar el ranking

Desde la raíz, con la biblioteca piloto local:

```powershell
.\.venv\Scripts\python.exe evaluation/connections/prepare.py --library data/pilot
```

Se prepara una selección inicial de 20 pasajes de documentos distintos: 12 en español, cuatro en inglés y cuatro en portugués, según los catálogos del piloto. Se buscan pasajes temáticos en las primeras páginas del cuerpo del artículo, sin consultar E5 ni sus resultados. Se conserva la huella del corpus y de cada fuente. El comando no sobrescribe un archivo existente.

La selección automática es un punto de partida para curación, no una muestra científicamente representativa. Un investigador debe comprobar idioma, legibilidad y utilidad de las selecciones, sustituir las que no sirvan y marcar casos positivos, difíciles y sin conexión conocida. Los casos se mantienen con juicio pendiente hasta completar esa revisión.

## Anotar utilidad

Antes de consultar resultados, editar el JSON privado:

- `case_type`: `positive`, `difficult` o `negative`.
- `judgment.status`: `reviewed` cuando haya terminado la anotación.
- `judgment.has_known_connection`: verdadero o falso según la revisión del corpus de evaluación.
- `judgment.relevant_sources`: fragmentos pertinentes, con los mismos campos que la fuente de origen: `document_id`, `page_number`, `start_char`, `end_char`, `page_sha`, `quote`.
- `judgment.note`: responsable, criterio y límites de la revisión. Revisar casos sin conexión por separado; la ausencia de una coincidencia no demuestra ausencia en la literatura.

Las fuentes anotadas deben existir en el corpus congelado. No producir juicios a partir de la propia lista del buscador. El investigador que anote de forma independiente no debe usar el informe diagnóstico como guía.

## Diagnóstico técnico y evaluación

Con la aplicación local iniciada con E5:

```powershell
.\.venv\Scripts\python.exe evaluation/connections/run.py --library data/pilot --diagnostic
```

Este modo permite medir los casos pendientes: consulta la API local, comprueba pasajes y diversidad y registra latencias. **No calcula ni acredita relevancia científica.** La generación de IA no interviene. La carga inicial del modelo queda fuera de esta medición porque el servidor ya está iniciado.

Tras anotar todos los casos, ejecutar sin `--diagnostic`. Devuelve Hit@5 sobre los casos con conexión conocida. Una sugerencia cuenta como coincidencia si cubre al menos el 80 % del fragmento pertinente anotado y corresponde a su documento, página y extracción. Informar el denominador y revisar manualmente el contexto: este criterio de solapamiento no valida por sí mismo el respaldo de una interpretación.

Se presentan aparte los casos negativos y cuántos reciben sugerencias. El motor propone vecinos por similitud y no dispone aún de un umbral de abstención calibrado. Por ello, un resultado no garantiza que exista una conexión útil.

Objetivos propuestos: un pasaje útil entre los cinco primeros en al menos el 80 % de los casos con conexión conocida y p95 inferior a dos segundos con modelo cargado. No son resultados alcanzados. Los cambios de extracción o de metadatos invalidan el conjunto congelado; preparar una revisión nueva sin sobrescribir juicios anteriores.
