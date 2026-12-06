# Corpus piloto — sociología del deporte

El [catálogo](sports_sociology.json) contiene 13 publicaciones y cuatro enlaces de citación esperados comprobados en bibliografías de las revistas. No son resultados del motor. El objetivo es empezar con una muestra intencional pequeña, con dos grupos temáticos, casos multilingües y referencias cruzadas reales; no estimar la cobertura de toda la disciplina.

## Estado

Páginas bibliográficas localizadas, 10 enlaces directos de PDF identificados. Descarga desde el entorno de ejecución bloqueada por falta de conectividad (DNS; también falló el descargador). No se han importado ni procesado artículos reales. GROBID y E5 reales siguen pendientes de evaluación. Algunas licencias son no comerciales o sin derivados: verificar las condiciones específicas antes de reutilizar o redistribuir. No guardar los PDF ni sus textos en GitHub.

## Protocolo local

1. Abrir la fuente oficial de cada artículo, descargar el PDF permitido en una carpeta privada corpus/pilot/ y nombrarlo con el id del catálogo. Para el artículo de boxeo, usar una sola versión. Verificar correspondencia de título, edición y DOI antes de importar.
2. Crear una biblioteca de prueba aislada: `ak --library data/pilot init`, luego `ak --library data/pilot import corpus/pilot`. Guardar los resultados, anotar PDF sin texto y verificar páginas y metadatos contra el original.
3. Ejecutar `ak --library data/pilot enrich-pending` con GROBID local. Verificar autores, DOI, fechas y referencias. Para cada enlace esperado, buscar los identificadores de los dos documentos y comprobar si links lo identifica. Clasificar extracción fallida, enlace incorrecto, candidato, enlace DOI y revisión humana; nunca rellenar los resultados automáticamente desde este catálogo.
4. Revisar los cuatro enlaces esperados a partir de los PDF originales. Registrar la decisión con review-reference. Exportar `ak --library data/pilot graph` y `ak --library data/pilot graph --include-doi` y comparar.
5. Etiquetar páginas pertinentes para las consultas en español, inglés y portugués, sin utilizar resultados del buscador como único criterio. Ejecutar evaluate para los modos text, semantic e hybrid con los mismos juicios. Reportar denominadores, tiempos, cobertura y errores.
6. Ampliar a 50 artículos y 30 consultas antes de considerar validadas las fases de viabilidad y búsqueda. Los dos artículos de Donoso y coautores tienen temáticas y muestras potencialmente relacionadas: no asumir independencia de evidencias sin revisar el diseño original.

Las consultas del catálogo son propuestas, no juicios de relevancia. Los enlaces esperados constituyen controles positivos parciales, no una evaluación exhaustiva de precisión/recall. No generar métricas científicas a partir de esta selección bibliográfica sin ejecutar el protocolo.
