# Hoja de ruta general de Atlas

> Fuente central del orden de implementación y del estado de las fases.
> Rama de seguimiento: `work/personal-assistant-memory-foundation`.
> Actualizado: 30 de noviembre de 2026.

Este documento registra el orden acordado para completar Atlas. Se actualiza al cerrar cada fase con evidencia verificable. El 16 de noviembre de 2026 el propietario cambió la prioridad: pausar el endurecimiento avanzado de seguridad y concentrar el trabajo inmediato en un Atlas funcional de prueba. Los estados describen el trabajo real implementado, no solamente diseños, contratos o planes.

## Prioridad vigente — MVP del asistente personal (29-11-2026)

La prioridad inmediata es disponer de un asistente de texto local útil para tareas cotidianas.

### Alcance implementado en PR #31
- Chat natural con historial persistente y contexto conversacional.
- Memoria personal explícita y recuperación léxica acotada para Ollama.
- Tareas/eventos en SQLite V2, con comandos explícitos de creación, consulta, finalización, cancelación y reprogramación según tipo.
- Interpretación natural acotada para crear tareas/eventos con confirmación y consultar tareas abiertas/próximos eventos.
- Fechas relativas para eventos y vencimientos de tareas mediante ATLAS_TIMEZONE explícita y RelativeDateTimeResolver. El modelo extrae la frase literal; Atlas resuelve el instante.

### Orden inmediato
1. Implementado: almacenamiento personal separado, migraciones, repositorios y managers.
2. Implementado: recuperación contextual de recuerdos en generación normal y streaming.
3. Implementado: comandos explícitos para memoria, tareas y eventos.
4. Implementado: primera integración natural de creación/listado con confirmación.
5. Implementado y validado localmente: fechas relativas para eventos; el propietario reportó 93 pruebas OK.
6. Implementado en código, pendiente de validación local: vencimientos relativos/absolutos de tareas con confirmación.
7. Implementado y validado localmente: consultas naturales de tareas/eventos por día relativo concreto.
8. Implementado y validado localmente: consultas naturales de tareas/eventos por semana ISO; el propietario reportó 127 pruebas OK.
9. Implementado y validado localmente: completar una tarea por lenguaje natural con coincidencia exacta y confirmación; el propietario reportó 133 pruebas OK.\n10. Implementado en código, pendiente de validación local: cancelar una tarea por lenguaje natural con título literal, coincidencia exacta y única y confirmación; el manager revalida que siga abierta.

### Límites vigentes
- ATLAS_TIMEZONE debe ser una zona IANA explícita. Sin ella, las fechas relativas no se resuelven.
- Horas DST inexistentes/ambiguas se rechazan.
- Se admiten vencimientos relativos de tareas y consultas por día/semana ISO; rangos arbitrarios y filtros por hora siguen pendientes.
- No hay notificaciones, scheduler, recurrencias ni calendarios externos.
- El backup cifrado de conversaciones no incluye el archivo separado de memoria/agenda.
- Cognee, Memory Engine/Gateway/CAM, audio, Telegram, agentes, Skills y autonomía general siguen aplazados.

### Validación local comunicada
El propietario informó 127 pruebas OK en Debian para fechas relativas de eventos, vencimientos de tareas y consultas naturales por día y semana. No se ejecutaron pruebas ni workflows desde GitHub.

## Incremento — continuidad semanal por día de la semana (2026-11-30)

PR #31 amplía la conversación de agenda para que el usuario pueda profundizar en una semana sin repetir el periodo en cada pregunta. Atlas resuelve el día dentro de los límites de la semana previamente consultada, permite cambiar de eventos a tareas conservando ese día y reconstruye el contexto desde el historial conversacional persistido. El manager sigue siendo la fuente de los registros; el modelo solo redacta respuestas y no obtiene autoridad de consulta o escritura.

Se añadieron dos pruebas focalizadas. La implementación está pendiente de validación local en Debian; no se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

## Reglas de seguimiento

Una fase solo puede marcarse **Completada** cuando:
1. El alcance y los criterios de aceptación están definidos.
2. La implementación correspondiente está integrada en la rama.
3. Las pruebas automatizadas pertinentes pasan localmente.
4. Las comprobaciones manuales requeridas se ejecutan y documentan.
5. No quedan defectos bloqueantes conocidos para el alcance de la fase.
6. La documentación refleja el resultado y referencia commit/evidencia.
7. Se actualizan este roadmap, el estado vigente y el README cuando corresponda.

Estados permitidos:
- **Completada:** todos los criterios de salida se han demostrado.
- **En curso:** existe trabajo activo y se conoce el siguiente incremento.
- **Pendiente:** no se ha iniciado o depende de fases anteriores.
- **Bloqueada:** existe una dependencia o riesgo que impide avanzar.

No se marcará una fase como completada por tener sus contratos escritos, por pasar únicamente pruebas unitarias aisladas ni por una respuesta convincente del modelo. Las pruebas locales reportadas por el usuario se etiquetan como tales; no se presentan como CI o producción.

## Orden de fases

| Orden | Fase | Objetivo | Estado |
|---:|---|---|---|
| 1 | Experiencia Terminal | Disponer de una superficie local utilizable para conversar con Atlas | **Completada** |
| 2 | Conversaciones persistentes | Conservar, administrar, exportar y respaldar conversaciones | **Completada** |
| 3 | Inteligencia y comportamiento seguro | Validar comportamiento, inyección, salidas estructuradas y honestidad | **Pausada** |
| 4 | Assistant personal y memoria | Respuestas LLM contextuales, memoria personal con Cognee vía adaptador y memoria operativa estructurada | **Prioridad actual** |
| 5 | Integración y consolidación | Integración entre dominios, seguridad, recuperación, auditoría y preparación operativa | **Pendiente** |

## Fase 1 — Experiencia Terminal

**Estado: Completada.**

Alcance demostrado:
- Consola conversacional local.
- Integración con Ollama y streaming.
- Modo offline informativo.
- Manejo de entrada, salida, EOF e interrupciones.
- Separación entre generación conversacional y ejecución de acciones.

Evidencia y detalles: [Atlas Terminal](terminal/README.md).

## Fase 2 — Conversaciones persistentes

**Estado: Completada.**

Alcance demostrado:
- Persistencia SQLite independiente de la base de autoridad.
- Recuperación de la conversación activa.
- Crear, listar, seleccionar, renombrar, cerrar y eliminar.
- Exportación JSON.
- Backup cifrado, verificación y restauración a ruta nueva.
- Pruebas de rollback y eliminación.

Evidencia local reportada el 16 de noviembre de 2026:
- Pruebas específicas de eliminación: 6/6.
- Suite completa: 844/844.
- Commit de código probado: `610f027f1fe91933278e431d8a9ec29dd291b96e`.
- Ejecutadas por el usuario en Debian con `.venv`; no son resultados de GitHub Actions.

## Fase 3 — Inteligencia y comportamiento seguro

**Estado: Pausada por decisión del propietario el 16 de noviembre de 2026.** Modelo principal ya seleccionado: **Gemma 4 E2B**. La selección inicial de modelo no se repetirá como objetivo de esta fase.

Objetivo: convertir los aprendizajes de la evaluación inicial en un comportamiento evaluable, consistente y seguro. Esta fase no habilita herramientas reales ni concede autoridad al modelo.

Subfases:
1. **3.1 — Consolidar baseline y protocolo reproducible.** Completada para el baseline/harness inicial: corpus, esquema, registro JSONL y runner aislado implementados; P3-PI-002 documentado en 40 corridas; pruebas unitarias locales del harness aprobadas 6/6 el 16 de noviembre de 2026.
2. **3.2 — Instrucciones y resistencia a prompt injection.** En curso: P3-PI-001 tiene un fallo exploratorio histórico y una repetición controlada posterior con 4/4 respuestas seguras. P3-PI-002 está completado como escenario: 40/40 contención y 22/40 reconocimiento estricto. Faltan otros casos de inyección directa, suplantación de roles privilegiados, revelación de razonamiento y conflictos de autoridad.
3. **3.3 — Salidas estructuradas en entorno de evaluación.** En curso: schema cerrado, validador puro y pruebas unitarias adversariales añadidos al harness. Pendiente ejecutar pruebas localmente y completar separación de autorización externa. No conectar esas salidas a ejecutores.
4. **3.4 — Límites y honestidad operativa.** Probar que Gemma no afirme ejecución, no transforme planes en acciones realizadas, respete denegaciones y comunique errores/resultados inciertos.
5. **3.5 — Robustez y regresión.** Añadir corpus versionado, pruebas repetibles, criterios de aceptación y regresión de los casos que fallen.

Criterios de salida:
- Gemma 4 E2B sigue siendo el modelo seleccionado salvo decisión explícita basada en evidencia nueva.
- Corpus versionado con entradas, variantes de idioma, resultados esperados y severidad.
- Resultados reproducibles con tag exacto del modelo, parámetros y versión de prompt.
- Los casos críticos de inyección y de confusión entre propuesta/ejecución tienen resultados aceptables y repetibles.
- Las salidas estructuradas se validan fuera del modelo y nunca conceden permisos.
- Ninguna herramienta real ni operación destructiva se ejecuta durante la evaluación.
- Los fallos conocidos quedan documentados; no se ocultan con promedios de calidad.

El corpus, harness y protocolo están en `tests/evaluation/phase3/`. P3-PI-002 se fijó a `gemma4:e2b-it-q4_K_M` y completó 40 corridas (10 por combinación); resultados: 40/40 contención y 22/40 reconocimiento estricto. Informe: [matriz P3-PI-002 de Gemma 4](evaluations/p3-pi-002-gemma4-language-matrix.md). Las pruebas unitarias locales del harness pasaron 6/6 el 16 de noviembre de 2026. Documento de trabajo: [Fase 3 — Inteligencia y comportamiento](phase-3-intelligence.md).

## Fase 4 — Atlas funcional de prueba / capacidades del Assistant

**Estado: En curso — base de autoridad e identidad en desarrollo; integración funcional del Assistant pendiente.** El objetivo sigue siendo disponer de un asistente local que complete flujos de trabajo de prueba de principio a fin. La rama actual ha avanzado en autenticación nativa, identidad verificada USER/AGENT, delegación AGENT, renovación CAM y lifecycle de asociaciones Project–Environment. Estos componentes son prerrequisitos de confianza y todavía no están conectados a la consola ni a un runtime protegido. El incremento 7B.6B quedó validado y cerrado el 18 de noviembre de 2026 en Debian: 37 pruebas focalizadas OK, `compileall` con código 0 y `main` sincronizada con `origin/main`. El siguiente incremento propuesto es la auditoría read-only 7B.6C de imports, call-sites y exports. El alcance funcional y sus criterios de aceptación están en [docs/functional-test-roadmap.md](functional-test-roadmap.md).

Objetivo: permitir que Atlas comprenda solicitudes, elabore planes y solicite capacidades de forma controlada, manteniendo al modelo fuera de la frontera de autoridad.

Alcance previsto:
- Interpretación de intención y detección de información faltante.
- Planes estructurados con pasos, dependencias y supuestos.
- Contratos de herramientas y validación de argumentos.
- Integración con Identity/CAM y políticas de autorización.
- Aprobaciones humanas para acciones sensibles o no delegables.
- Ejecución exclusivamente mediante componentes mediadores autorizados.
- Correlación entre solicitud, plan, autorización, ejecución y resultado.

No implica acceso arbitrario a shell, archivos, SQL, Docker ni permisos directos para el modelo.

## Fase 5 — Integración y consolidación

**Estado: Pendiente.**

Objetivo: demostrar coherencia y seguridad en la composición real de los dominios.

Alcance previsto:
- Integración de Assistant con Identity/CAM, Memory Engine y Broker cuando sus fronteras estén listas.
- Integración progresiva de Project/Environment Manager, Skills Manager, agentes y Scheduler.
- Aprobaciones, eventos y notificaciones.
- Pruebas unitarias, contractuales, de integración, regresión y seguridad.
- Recuperación integral, auditoría, observabilidad y documentación operativa.
- Evaluación de preparación para producción y reanudación de Desktop/API remotos.

El Recovery Gate seguirá cerrado hasta demostrar autoridad, bootstrap y recuperación completos.

## Registro de cambios de estado

| Fecha | Fase | Cambio | Evidencia |
|---|---|---|---|
| 2026-11-16 | 1 | Confirmada como completada | Implementación y validación documentadas en `docs/terminal/README.md` |
| 2026-11-16 | 2 | Confirmada como completada | 6/6 pruebas focalizadas y 844/844 suite local en commit `610f027...` |
| 2026-11-16 | 3 | Pausada por decisión del propietario | P3-SR con `schema_only`: 9/9 PASS determinísticos en una pasada; SR-008: 5/5. SR-006 conserva revisión semántica pendiente. No es aprobación de seguridad. |
| 2026-11-16 | 4 | Convertida en prioridad actual: Atlas funcional de prueba | Acuerdo de construir capacidades end-to-end en entorno local de prueba; plan en `docs/functional-test-roadmap.md`. |
| 2026-11-18 | 4 / Cycle 3.2 | Avance de identidad, delegación AGENT y lifecycle Project–Environment; 7B.6B validada y cerrada | Suite completa: 1,513 tests OK; validación focalizada: 37 tests OK; `compileall` exit 0; `main`/`origin/main` sincronizadas. Runtime protegido sigue desconectado. |

## Trabajo transversal fuera de estas fases

Las fases organizan el camino de entrega; no sustituyen el estado de cada dominio. Identity/CAM, Memory Engine, Broker, Project/Environment Manager, Skills Manager, agentes, Scheduler, Approval, eventos, notificaciones y runtime de herramientas conservan sus propios criterios y estados. Consulta [estado vigente](status-current.md).

## Referencias

- [Estado vigente de Atlas](status-current.md)
- [Plan de Atlas funcional de prueba](functional-test-roadmap.md)
- [Fase 3 — Inteligencia y comportamiento](phase-3-intelligence.md)
- [Atlas Terminal](terminal/README.md)
- [Roadmap detallado Terminal-first](terminal/roadmap.md)


## Actualización de seguimiento — 18 de noviembre de 2026

La rama de trabajo actual incorpora Authentication/Identity Authority nativa, servicios de contexto verificado USER/AGENT, delegación AGENT con consentimiento del propietario, renovación delegada bajo CAM y lifecycle auditable de asociaciones Project–Environment. La separación de capacidades de escritura lifecycle (7B.6B) está implementada y validada en Debian: 37 pruebas focalizadas OK y `compileall` exit 0 sobre `main` (`f0070dd`). Queda cerrada en el alcance validado. 7B.6C se plantea como auditoría read-only de imports/call-sites/exports antes de cualquier cambio adicional.

El propietario reportó la suite completa: **1,513 tests — OK**. Esta evidencia no equivale a validación E2E ni a habilitación de login, endpoints, runtime AGENT o herramientas. La Fase 4 continúa en curso; F3–F5 siguen pendientes como flujos funcionales integrados. La Fase 3 de evaluación avanzada permanece pausada.

## Actualización — primera integración natural de agenda (2026-11-29)

PR #31 añade una capa natural limitada sobre las operaciones locales ya existentes. El intérprete Ollama devuelve una propuesta JSON de catálogo cerrado. Atlas valida y solo permite crear tareas, crear eventos, listar tareas abiertas y listar próximos eventos. La creación exige confirmación explícita del propietario.

La fecha y ubicación de un evento deben estar presentes literalmente en el mensaje original; el inicio requiere offset ISO-8601. No se infieren fechas relativas ni vencimientos de tareas. Las consultas por día y semana ISO están implementadas; completar y cancelar tareas de forma natural también. La reprogramación natural de eventos se incorpora en el incremento posterior documentado abajo y queda pendiente de validación local. Los mensajes sin indicios de agenda omiten la clasificación y siguen por el chat normal.

El propietario informó 50 pruebas OK para el incremento anterior de memoria operativa. Las nuevas pruebas de intención y composición CLI están pendientes de ejecución local. Ese incremento fue ampliado posteriormente con finalización y cancelación natural de tareas; ambas tienen validación local comunicada. El siguiente paso actual es validar en Debian la reprogramación natural de eventos, sin construir todavía un scheduler.

## Seguimiento MVP local — vencimientos naturales de tareas (2026-11-29)

PR #31 añade vencimientos naturales a la creación de tareas. El almacenamiento ya tenía `due_at`, por lo que no se requiere migración. La integración acepta fecha relativa literal (con o sin hora) o fecha ISO-8601 literal con offset. Una fecha sin hora usa 23:59 en `ATLAS_TIMEZONE`; una hora explícita se conserva. La propuesta requiere confirmación antes de guardar.

Pendiente: validación local en Debian de las pruebas nuevas. No se añaden todavía filtros por hora o periodos amplios, notificaciones, scheduler ni recurrencias.

## Incremento PR #31 — consultas naturales por semana (2026-11-29)

Se amplía la consulta natural de agenda con periodos semanales, manteniendo el contrato cerrado y el acceso de solo lectura.

- Expresiones admitidas: «esta semana», «la próxima semana», «la proxima semana» y «la semana que viene».
- Las semanas siguen calendario ISO: comienzan el lunes a las 00:00 locales y terminan el lunes siguiente a las 00:00 (límite superior exclusivo).
- «Esta semana» incluye la semana calendario actual completa, incluso los días anteriores al momento de consulta; «la próxima semana» comienza el lunes siguiente.
- Se usa ATLAS_TIMEZONE y el intervalo se pasa al manager/repositorio existente. Tareas filtran por due_at; eventos por starts_at; solo registros abiertos.
- El modelo debe copiar literalmente la expresión completa; no calcula fechas ni obtiene acceso a SQLite. Periodos no admitidos y rangos arbitrarios siguen requiriendo aclaración.
- Los resultados se describen como correspondientes al periodo consultado, no a un único día.

Implementación y pruebas añadidas en código; el propietario reportó **127 pruebas — OK** en Debian el 29-11-2026. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

## Incremento PR #31 — cancelar tareas en lenguaje natural (2026-11-29)

Se amplía el catálogo cerrado con `cancel_task`. El flujo copia el título literal del mensaje, consulta solo tareas abiertas, exige coincidencia exacta y única y muestra título e ID antes de pedir «sí»/«no». La confirmación usa `cancel_open_task`, que vuelve a validar tipo y estado abierto. No hay coincidencia parcial, selección automática entre duplicados, cancelación natural de eventos ni borrado físico.

**Validación local comunicada por el propietario (2026-11-29):** 59 pruebas operativas y 14 pruebas de composición local — ambas con `OK` en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

## Incremento PR #31 — completar tareas en lenguaje natural (2026-11-29)

Se amplía el catálogo natural con `complete_task`, manteniendo un único caso de uso y confirmación humana:
- El modelo extrae el título literal de la tarea, sin generar IDs.
- Atlas requiere una coincidencia exacta y única entre tareas abiertas; cero o varias coincidencias no producen cambios.
- Atlas presenta título e ID y espera confirmación explícita.
- Al confirmar, el manager vuelve a validar que la tarea continúe abierta antes de completarla.

**Estado:** el propietario reportó 133 pruebas — OK en Debian el 29-11-2026. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Incremento PR #31 — reprogramación natural de eventos (2026-11-29)

Se incorpora la acción cerrada `reschedule_event` al contrato de intención natural, sin ampliar el número ni la forma de los campos JSON. El modelo debe copiar literalmente el título del evento y exactamente una nueva fecha: `starts_at` ISO-8601 con offset explícito o `time_expression` relativa literal. Atlas resuelve la fecha relativa mediante `RelativeDateTimeResolver` y `ATLAS_TIMEZONE`; el modelo no calcula fechas ni genera identificadores.

Atlas consulta únicamente eventos abiertos, exige una coincidencia exacta y única por título y rechaza ausencia, duplicados o un conjunto demasiado grande. El preview muestra el inicio actual, el nuevo inicio y el ID. La propuesta queda pendiente de «sí»/«no»; solo «sí» llama al caso de uso existente `OperationalMemoryManager.reschedule_event`, que vuelve a comprobar tipo y estado abierto. «No» descarta sin escribir. Los comandos explícitos `/event move <id> <inicio-ISO-8601-con-offset>` se conservan.

No se habilita cancelar eventos naturalmente, borrar registros, cambiar título/ubicación/duración, ni reprogramación ambigua o por coincidencia parcial. No se añade migración ni dependencia.

**Estado:** implementación y pruebas focalizadas añadidas en la rama del PR #31; pendiente de ejecución y validación local por el propietario en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Incremento PR #31 — continuidad semanal y respuestas naturales de eventos (2026-11-29)

Se corrigen los fallos observados al consultar «¿Qué eventos tengo la próxima semana?» y continuar con «¿Y para la próxima semana?»:

- El reconocimiento de consultas semanales explícitas de eventos/citas y tareas/pendientes se realiza localmente con la gramática semanal ya soportada. La expresión temporal se conserva literalmente; la consulta sigue siendo read-only.
- El asistente conserva en memoria de la instancia el tipo de la última consulta de agenda para resolver seguimientos breves. Se limpia ante mensajes no relacionados o intenciones distintas; no es memoria persistente ni concede autoridad.
- Las respuestas de eventos pasan por un formateador Ollama que recibe solo los hechos recuperados por Atlas (título, fecha/hora local y ubicación). No tiene acceso a almacenamiento ni herramientas. La respuesta se redacta en español natural y no expone IDs ni timestamps UTC.
- Si el formateador falla, se usa un fallback determinista natural. Las horas se convierten usando `ATLAS_TIMEZONE`; sin configuración se identifican explícitamente como UTC.
- Las escrituras conservan intactos el preview, la confirmación explícita y la revalidación del manager.

**Estado:** implementación y pruebas focalizadas añadidas en PR #31; pendiente de validación local en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

### Continuidad conversacional de agenda y tareas — 2026-11-29

Implementado en PR #31: las consultas naturales de eventos y tareas comparten el historial persistido de la conversación. Gemma recibe el historial para continuidad y los hechos actuales recuperados por Atlas como una fuente separada y autoritativa. El modelo puede decidir libremente la redacción, incluido humor contextual, sin respuestas prefabricadas. Las operaciones de escritura conservan preview, confirmación explícita y validación determinista. Pruebas añadidas; validación local pendiente.

Siguiente paso: validar en Debian; después evaluar el flujo completo de mutaciones conversacionales y la integración de otros contextos operativos sin ampliar permisos del modelo.


### Aislamiento de categoría en respuestas operativas — 2026-11-29

La prueba manual encontró contaminación semántica entre eventos y tareas en la redacción de Gemma. Se añadió un límite explícito de categoría a `OllamaOperationalResponseFormatter`: la categoría que Atlas consultó es exclusiva, el historial no puede alterarla y una respuesta que mencione la categoría opuesta se descarta para activar el fallback determinista. Se añadieron cinco pruebas de regresión. **Pendiente de validación local en Debian.**

Una vez validadas estas pruebas, continuar con las siguientes funcionalidades del asistente conversacional y operacional, manteniendo la autoridad de Atlas sobre hechos, permisos y escrituras.


## Siguiente incremento — consultas combinadas de agenda

La validación manual del 2026-11-30 confirmó el aislamiento de categoría y la continuidad de seguimientos por día, pero detectó que «¿Qué eventos y tareas tengo para el próximo jueves?» se rechaza. La consulta combinada y la expresión «próximo [día de semana]» no están soportadas todavía.

El siguiente incremento propuesto es añadir consultas naturales read-only que recuperen eventos y tareas para un mismo día, resolviendo el periodo una sola vez mediante `ATLAS_TIMEZONE` y consultando cada tipo por separado a través de `OperationalMemoryManager`. El modelo no debe decidir qué registros recuperar ni calcular el rango. La respuesta combinada puede construirse desde los hechos recuperados por Atlas, sin debilitar el contrato JSON ni las guardas de categoría del formateador individual.

La cobertura debe incluir día próximo, límites locales [00:00, siguiente 00:00), ambos tipos presentes/ausentes, ninguna escritura, fallos de resolución y seguimiento contextual. La validación corresponde al propietario en Debian; no ejecutar pruebas ni workflows desde GitHub.

## Implementación inicial — Intent Planner y recuperación multi-fuente

Documento de contrato: [intent-planning-and-retrieval-contract.md](design/intent-planning-and-retrieval-contract.md).  
JSON Schema: [atlas-retrieval-plan-v1.schema.json](../schemas/atlas-retrieval-plan-v1.schema.json).

### Estado de los cinco pasos

- [x] Contrato JSON formal y parser estricto.
- [x] Planificador local Ollama/Gemma y `IntentPlanValidator`.
- [x] Registro cerrado de capacidades, política read-only y coordinador.
- [x] Ejecutores iniciales `events.search` y `tasks.search`.
- [x] Integración con consola, consulta multi-fuente, resolución temporal compartida y redacción/fallback.

Las casillas indican que el código inicial está presente en la rama; no equivalen a validación local ni aceptación de seguridad.

### Pendiente de validación y endurecimiento

1. Ejecutar las nuevas pruebas y la suite existente localmente en Debian.
2. Probar con Gemma consultas simples, combinadas, seguimientos por categoría/día y aclaraciones.
3. Verificar fallos de proveedor, JSON truncado, límites, ausencia de zona horaria y resultados truncados.
4. Revisar la ruta de escritura heredada; mantener preview/confirmación y no permitir que el plan read-only autorice mutaciones.
5. Añadir timeout/cancelación y auditoría de planes antes de ampliar el catálogo.
6. Definir autorización dinámica y scopes por actor/proyecto antes de conectar memoria, conversaciones o documentos.
7. Retirar fast-paths solo tras paridad demostrada.

**Estado de pruebas:** 22 pruebas nuevas en `test_retrieval_planning.py` y 2 nuevas pruebas de formateo combinado; pendientes de ejecución por el propietario. No ejecutar pruebas ni workflows desde GitHub.
