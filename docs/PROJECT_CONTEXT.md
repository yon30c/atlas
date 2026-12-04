## Decisión vigente — contrato semántico del Model Runtime (2026-12-03)

El propietario aprobó avanzar con el diseño del contrato semántico del runtime. La propuesta versionada `atlas-model-interaction/1` está documentada en `docs/contracts/model-interaction-atlas-model-interaction-1.md`.

Estructuras: `ModelTurnRequest`, `ModelDecision`, `CapabilityCall`, `CapabilityResult`, `ModelMessage` y `CapabilityDescriptor`. El modelo devuelve exactamente una modalidad: `final`, `clarification` o `invoke`. Las invocaciones identifican capacidad, versión, argumentos y `call_id`; Atlas genera el `invocation_id` interno. Los resultados distinguen `success`, `rejected`, `approval_required`, `error`, `partial` y `uncertain`.

El contrato establece lotes independientes y ordenados, referencias canónicas opacas de recursos, claves de idempotencia generadas por Atlas, reconciliación antes de reintentar escrituras inciertas, aclaraciones y aprobaciones como flujos distintos, límites del runtime y trazabilidad. El modelo decide semánticamente; Atlas conserva identidad, autoridad, catálogo, política, validación y ejecución.

**Estado:** diseño semántico documentado y aprobado como base de trabajo; no implementado. No se modificó código ni se ejecutaron pruebas, compilaciones o workflows desde GitHub.

**Siguiente paso:** definir el contrato neutral del puerto LLM y la normalización de respuestas/errores del proveedor. Después se comprobará la compatibilidad real de Ollama/Gemma. No elegir todavía un formato específico del proveedor.

Documento: [contrato semántico del Model Runtime](contracts/model-interaction-atlas-model-interaction-1.md).

---


## Decisión vigente — autonomía de Atlas Personal Memory con Cognee (2026-12-03)

El propietario aprobó que Atlas tenga autonomía completa sobre su propia memoria personal: puede consultar, crear, actualizar, consolidar, organizar, relacionar, invalidar y eliminar recuerdos sin autorización ni confirmación por operación. Cognee será el backend canónico de esa memoria, detrás de Atlas Personal Memory Service/Gateway y un adaptador.

La memoria pertenece a la identidad AGENT de la instancia Atlas y se limita a un namespace Cognee fijo. No es el Memory Engine genérico PRIVATE/PROJECT, el historial conversacional ni la memoria operativa de tareas/eventos. Las reglas de aprobación humana y OwnerDecisionProof del Memory Engine genérico no se aplican a este dominio.

La autonomía de memoria **no** permite instalar/reconfigurar Cognee, cambiar permisos, credenciales, servicios, contenedores, archivos arbitrarios ni configuración del servidor. Toda administración del host e infraestructura sigue requiriendo autorización explícita y los controles administrativos correspondientes.

**Estado:** decisión y contrato documentados; Cognee no está instalado ni integrado. La memoria SQLite de PR #31 permanece como implementación transitoria y no debe retirarse antes de una migración a Cognee verificada. PR #31 continúa abierto y Draft. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** inspección estática de Cognee, fijación de versión/commit candidato y diseño del contrato del adaptador; después, PoC aislada con datos sintéticos.

Documentos normativos y de diseño:
- `docs/contracts/atlas-personal-memory.md`
- `docs/design/cognee-adoption-evaluation.md`
- `docs/design/personal-assistant-memory-integration.md`

---

## Corrección del flujo de seguimiento de Intent Planner — 2026-11-30

La reproducción conversacional más reciente mostró que, después de una consulta combinada de eventos y tareas para «la próxima semana», «¿Y la semana siguiente?» fue rechazada y el seguimiento posterior «¿Y tareas?» recuperó el periodo anterior. La inspección identificó que `ConsoleOperationalAssistant._execute_retrieval_plan()` tenía una excepción que desviaba los seguimientos de periodo y categoría a una interpretación determinista local cuando existía contexto. Por tanto, Gemma no recibía esas preguntas y no podía formular los nuevos planes.

**Corrección publicada en esta rama:**

- Se eliminó el bypass local para seguimientos de lectura. Las consultas operativas y los seguimientos breves que llegan al flujo de recuperación se envían a `OllamaRetrievalPlanner`, incluyendo «¿Y la semana siguiente?» y «¿Y tareas?».
- Se reescribió íntegramente el prompt de `OllamaRetrievalPlanner` en inglés, manteniendo el protocolo JSON y sus nombres de campos/valores exactos.
- El prompt ahora exige continuidad conversacional: cambiar solo el periodo conserva las categorías anteriores; cambiar solo la categoría conserva el periodo; una consulta combinada conserva ambas categorías cuando solo cambia el periodo; y una aclaración se usa cuando el contexto no basta.
- Se añadieron pruebas de integración con un planificador secuencial simulado. Comprueban que Gemma recibe cada turno y el historial, que una consulta combinada conserva eventos y tareas al avanzar el periodo y que el seguimiento «¿Y tareas?» mantiene el nuevo periodo.
- Las escrituras siguen excluidas del Retrieval Planner y continúan usando el flujo separado de propuesta y confirmación. No se ampliaron capacidades ni permisos.

**Aclaración del diagnóstico:** `_remember_retrieval_week_scope()` recibe el `RetrievalPlan` original, cuyas solicitudes conservan `time_range` como objeto JSON; la normalización a texto ocurre dentro del validador/coordinador. Por eso la supuesta incompatibilidad de tipos señalada en el diagnóstico preliminar no era un defecto real y no se cambió esa función.

**Validación pendiente:** los cambios de código y las nuevas pruebas están publicados, pero no se han ejecutado. El propietario debe actualizar Debian y ejecutar la suite focalizada de recuperación antes de repetir la sesión real con Gemma. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. PR #31 permanece abierto y en Draft; no integrar ni cambiar su estado sin autorización explícita.

**Secuencia manual que debe verificarse:**

1. «¿Qué eventos y tareas tengo para la próxima semana?»
2. «¿Y la semana siguiente?» — debe conservar eventos y tareas y avanzar el periodo.
3. «¿Y tareas?» — debe conservar la semana siguiente y solicitar solo tareas.

También debe verificarse el seguimiento de categoría individual: consulta de eventos para esta semana, seguida de «¿Y tareas?» y «¿Y eventos?», conservando el mismo periodo en ambos turnos.

---

# Atlas — contexto operativo del proyecto

## Estado de la validación conversacional del Intent Planner y correcciones — 2026-11-30

El propietario reportó que las 35 pruebas focalizadas de recuperación finalizaron con `OK` y que la consulta real «¿Qué eventos y tareas tengo para la próxima semana?» ya recuperó un evento (cita en el dentista, jueves 3 de diciembre de 2026 a las 10:00 a. m.) y ninguna tarea. Esto valida el flujo combinado básico en ese checkout; no demuestra todavía los seguimientos ni la derivación de escrituras.

La misma sesión reveló tres fallos independientes:

1. «¿Y la semana siguiente?» llegó al coordinador y fue rechazada. La inspección confirmó que `RelativeDateTimeResolver` no reconocía esa expresión. Se añadió soporte explícito: «la semana siguiente» es el periodo posterior a «la próxima semana» (lunes de la semana actual + 14 días).
2. «¿Qué tareas tengo para esta semana?» fue rechazada por `request_fields_unknown fields=limit`. El contrato no se relajó ni se añadieron reparaciones genéricas: el prompt ahora pide omitir `limit` y usar el valor seguro predeterminado de Atlas (20), evitando el patrón que Gemma interpretaba mal. El parser continúa rechazando campos externos desconocidos.
3. «Agrega una tarea para mañana: pagar la factura» fue rechazada por el intérprete heredado antes de crear una propuesta. No hubo escritura. Se añadió un ejemplo JSON literal de `create_task` al prompt y logging de rechazo con códigos estáticos, sin registrar texto del usuario ni salida del modelo.

Se añadieron regresiones para la semana posterior, las nuevas instrucciones del planificador, la extracción de creación de tareas y el logging seguro del intérprete. **Estas nuevas pruebas y correcciones están pendientes de ejecución local.** El resultado previo de 35 pruebas OK y la consulta combinada exitosa corresponden al código anterior a estas correcciones; no atribuirles validación de los cambios nuevos. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso local:** ejecutar `test_relative_datetime.py`, `test_retrieval_planning.py` y `test_ollama_operational_intent.py`; después repetir la consulta combinada, «¿Y la semana siguiente?», «¿Qué tareas tengo para esta semana?» y la propuesta de crear tarea. La creación debe mostrar preview y pedir confirmación; no debe escribir antes de «sí». Si el intérprete vuelve a rechazar, compartir la línea segura `operational intent rejected reason=...`.

---


## Diagnóstico del error devuelto por Ollama — 2026-11-29

Tras aprobar las 25 pruebas focalizadas, el propietario repitió la consulta y el registro mostró `stage=planner`, `error_type=ContractError`, `cause_type=OllamaResponseError`. Esto confirma que la excepción nace en el adaptador de Ollama antes de validar el JSON del plan y antes de ejecutar el coordinador. No hubo modificaciones.

Se inspeccionó `OllamaProvider.generate()`: una `OllamaResponseError` puede representar HTTP no exitoso, error explícito del proveedor, respuesta JSON/estructura incompatible o contenido vacío. La clase ahora conserva metadatos diagnósticos seguros (`reason_code` y, cuando aplica, `http_status`). El planificador registra únicamente esa categoría y el código HTTP; nunca registra el texto de error del proveedor, prompts, historial ni contenido generado.

Se añadió una prueba que comprueba el registro de categoría/estado HTTP y la ausencia de datos sensibles. Los cambios están publicados en la rama, pero todavía requieren validación local. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. No se modificaron permisos ni el contrato de recuperación.

**Siguiente paso:** actualizar Debian, ejecutar las pruebas focalizadas de recuperación y adaptador Ollama, repetir la consulta y compartir las líneas `retrieval planner provider failure reason=... http_status=...` y `operational retrieval rejected ...`. La categoría permitirá distinguir un HTTP error de un error del proveedor o de una respuesta malformada.
 
---


## Diagnóstico del rechazo del planificador — 2026-11-29

El propietario ejecutó en Debian la prueba focalizada de recuperación con resultado aprobado y una consulta real de «eventos y tareas para la próxima semana». El runtime registró `stage=planner`, `error_type=ContractError`, `cause_type=none`. Por tanto, el fallo ocurre antes del coordinador y de cualquier executor; no se ejecutaron capacidades ni hubo modificaciones.

La inspección de `OllamaRetrievalPlanner` confirma que la salida del proveedor se entrega a `RetrievalPlan.from_json()`, que exige JSON estricto y coherencia exacta del contrato. El registro anterior no permitía distinguir JSON malformado, estructura desconocida, incoherencia del outcome o truncamiento.

Se añadió diagnóstico con códigos estáticos y no sensibles en el adaptador del planificador: tipo de respuesta inválido, salida truncada y categorías de rechazo del parser. No registra el mensaje del usuario, historial, salida de Gemma ni texto de excepciones. Se añadió una regresión para comprobar que el código `invalid_json` no expone contenido de entrada ni de respuesta.

**Validación:** el propietario aprobó la prueba focalizada anterior a este incremento. Los cambios de diagnóstico recién añadidos están pendientes de validación local en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. No se flexibilizó el contrato ni se modificó la política de permisos.

**Siguiente paso:** actualizar la rama en Debian, ejecutar `test_retrieval_planning.py` y repetir la consulta combinada. Compartir la nueva línea `retrieval planner rejected plan reason=...` (o `retrieval planner rejected response reason=...`) para corregir la causa exacta.

---


> **Última actualización:** 2026-11-30.
> **Repositorio:** [yon30c/atlas](https://github.com/yon30c/atlas)
> **Propósito:** documento de transferencia de contexto para continuar el desarrollo sin reconstruir decisiones ni confundir código publicado, código en ramas y validación local.

## Estado operativo vigente — 2026-11-30

## Incremento más reciente — Intent Planner y recuperación multi-fuente (2026-11-30)

La rama activa integra el contrato `atlas-retrieval-plan/1` para consultas de agenda:

- Gemma produce un plan JSON declarativo; no invoca herramientas ni ejecuta consultas.
- `IntentPlanValidator`, `CapabilityRegistry`, `RetrievalPolicy` y `RetrievalCoordinator` validan estructura, capacidades, argumentos, procedencia temporal, permisos y presupuesto antes de ejecutar.
- El catálogo actual contiene únicamente `events.search` y `tasks.search`, ambas read-only sobre `OperationalMemoryManager`.
- Una consulta combinada puede recuperar eventos y tareas con una sola resolución temporal compartida.
- Gemma redacta únicamente a partir de resultados normalizados por Atlas; ante fallo o truncamiento se utiliza fallback determinista.
- Las escrituras siguen fuera del protocolo y conservan el flujo separado de preview y confirmación.

La continuidad contextual por semana/día (por ejemplo, «¿Y el miércoles?» y luego «¿Y las tareas?») también está implementada; Atlas resuelve el día dentro del periodo consultado y vuelve a consultar el almacenamiento.

**Validación automatizada:** el propietario reportó la suite completa en Debian: `Ran 1753 tests in 34.501s — OK (skipped=1)`. El SHA local exacto no fue incluido. **Pendiente:** prueba conversacional manual con Gemma para consulta combinada, aclaraciones, seguimientos y separación de escrituras. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

> Esta sección prevalece sobre snapshots históricos. La prioridad es un asistente personal local utilizable. PR #31 contiene memoria personal contextual, agenda SQLite e interpretación natural limitada.

- **Repositorio:** yon30c/atlas.
- **Rama:** work/personal-assistant-memory-foundation; PR #31 abierto como Draft. No se modifica main.
- **Incremento de presentación de consola:** implementación y regresiones añadidas en la rama activa. PR #31 sigue abierto, Draft y sin merge.
- **Base conversacional:** consola local, Ollama, streaming e historial SQLite persistente.
- **Memoria personal:** archivo SQLite separado, comandos /remember, /memories, /forget ID CONFIRM y recuperación léxica acotada conectada al contexto normal/streaming.
- **Memoria operativa:** tabla operational_entries en el archivo privado de memoria; modelos, repositorio, manager y comandos explícitos para tareas/eventos.
- **Lenguaje natural:** catálogo cerrado para crear tarea, crear evento, listar tareas abiertas, listar próximos eventos y completar una tarea. Las altas y la finalización requieren confirmación explícita; las consultas son de solo lectura.
- **Fechas absolutas:** ISO-8601 con offset literal del usuario.
- **Fechas relativas:** eventos requieren día y hora explícitos; tareas aceptan fecha sola o fecha/hora. RelativeDateTimeResolver usa reloj y ATLAS_TIMEZONE (zona IANA obligatoria). En tareas, una fecha sin hora vence a las 23:59 locales. El LLM solo extrae la frase temporal literal; Atlas calcula la fecha, presenta el resultado y espera confirmación.
- **DST:** horas locales inexistentes o ambiguas se rechazan; alternativa: fecha ISO con offset.
- **Sin zona configurada:** la creación natural relativa no propone escritura y solicita configurar ATLAS_TIMEZONE.
- **Límites:** consultas naturales admiten días concretos y semanas ISO; no hay filtros por hora ni rangos arbitrarios. Completar tareas está implementado y validado localmente (133 pruebas OK). La cancelación natural de tareas está implementada y validada localmente (59 pruebas operativas y 14 de composición, ambas OK). La reprogramación natural de eventos está implementada en el incremento actual y pendiente de validación local. Cancelar eventos, borrar registros, notificaciones, recurrencias y scheduler siguen pendientes.
- **Aislamiento:** el LLM no recibe acceso a SQLite, SQL, archivos, shell ni herramientas genéricas.
- **Backup:** el backup cifrado de conversaciones no incluye aún el archivo separado de memoria/agenda.
- **Validación local:** además de los grupos focalizados reportados previamente, el propietario confirmó la suite completa en Debian: 1,753 pruebas, `OK (skipped=1)`, 34.501 s. El SHA local exacto no fue incluido. La prueba conversacional manual del Intent Planner con Gemma sigue pendiente. No se ejecutaron pruebas ni workflows desde GitHub.
- **Fuera del MVP:** Cognee, integración avanzada Memory Engine/CAM/Gateway, audio, Telegram, calendarios externos, agentes, Skills y autonomía general.

### Presentación uniforme de la consola — 2026-11-29

- Contrato visual: toda respuesta del asistente comienza con `Atlas>`, sin importar su origen.
- La responsabilidad vive en `run_console()` mediante un helper común; los command handlers y adaptadores no deben añadir prefijos por su cuenta.
- El runtime no streaming y las respuestas de `command_handler` pasan por el helper común. Se evita duplicar el prefijo si ya está presente.
- El streaming escribe `Atlas>` una sola vez antes de los tokens; si termina con error, el mensaje de error también se presenta con el mismo prefijo.
- Todos los mensajes generados por Atlas, incluida bienvenida, ayuda, respuestas, errores, cierre e interrupción, usan el prefijo `Atlas>`. Solo el prompt de entrada `Tú>` y el control de pantalla conservan su formato propio.
- Se añadió `tests/unit/test_console.py` y se ajustaron las expectativas de `tests/unit/test_local_console_composition.py`. El propietario reportó ambas ejecuciones locales como correctas: `python -m unittest discover -s tests -p 'test_console.py' -v` y `python -m unittest discover -s tests -p 'test_local_console_composition.py' -v`. No se ejecutaron pruebas ni workflows desde GitHub.

### Metodología de trabajo

1. Trabajar directamente en GitHub; no usar ChatGPT Work.
2. Inspeccionar rama, archivos y documentación antes de modificar.
3. No ejecutar pruebas, compilaciones ni workflows durante el trabajo remoto.
4. El propietario ejecuta pruebas en Debian y comparte resultados.
5. No modificar main, no integrar PR sin decisión explícita.
6. Mantener README, estado vigente, roadmap y este contexto sincronizados.
7. Distinguir código implementado, validación local reportada y capacidades pendientes.

**Siguiente paso:** ejecutar la prueba conversacional manual del Intent Planner con Gemma en Debian. No ampliar el catálogo ni retirar el intérprete heredado hasta validar consultas combinadas, aclaraciones, seguimientos y separación de escrituras.

## Snapshot operativo anterior — 2026-11-21 (histórico)

> La siguiente sección conserva la evidencia técnica de autoridad/IPC de esa fecha. No debe interpretarse como prioridad de producto vigente.

- **Repositorio:** `yon30c/atlas`.
- **Rama de trabajo activa:** `work/systemd-socket-activation-probe-contract-alignment`.
- **PR #29:** [Alinear probe systemd con atlas-admin/1 y registrar puertas del listener](https://github.com/yon30c/atlas/pull/29), integrado en `main` mediante merge commit `c4e5655c37f4d7bd21d431d1c855b8f0cb2c0d0b`.
- **HEAD de código validado en PR #29:** `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`. Los commits documentales posteriores quedaron incluidos en el merge commit indicado arriba.
- **Base estable:** `main` en `74fcc6461c3ad8b802ef765b9d1e8aa478dcc552`; PR #28 ya integrado.
- **Validación de la base `main`:** el propietario reportó 1.590 tests: `OK (skipped=1)`, 34.895 s, Python 3.13.5, sobre `74fcc6461c3ad8b802ef765b9d1e8aa478dcc552`.
- **Validación local de PR #29:** confirmada por el propietario en Debian 13 sobre HEAD exacto `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`, con árbol limpio y sincronizado con `origin`.
  - Probe `tests/integration/systemd_socket_activation/run_user_manager_test.py`: `PASS` para activación systemd user-manager, validación del descriptor, dos activaciones, ownership/mode privados y limpieza delegada al harness con `RemoveOnStop=no`.
  - Suite completa: `Ran 1590 tests in 34.753s` / `OK (skipped=1)`.
  - La evidencia valida ese HEAD de PR #29 en el entorno Debian comunicado; no demuestra system-manager, separación de privilegios, transporte de producción ni despliegue. No se ejecutaron pruebas, compilaciones ni workflows remotos desde GitHub.
- **Estado IPC:** contrato `atlas-admin/1` y handler/prototipo para conexiones ya aceptadas; la única operación funcional sigue siendo `authority.ping`. No existe listener persistente, daemon administrativo ni acceso administrativo real a SQLite.
- **Endpoint/transporte:** no hay transporte aprobado para producción. Listener propio sobre directorio privado (A) es únicamente candidato al siguiente probe temporal; socket activation systemd sobre filesystem (B) está suspendida por la colisión destructiva observada en Debian systemd 257.13; AF_UNIX abstracto (C) es experimental y conserva riesgos de preclaim/DoS y ausencia de DAC.
- **Operaciones restantes:** las seis operaciones administrativas restantes continúan bloqueadas/no implementadas funcionalmente.
- **Siguiente paso:** diseñar y ejecutar probes separados para A (listener propio) y C (AF_UNIX abstracto), sin asumir aprobación de transporte. No se ejecutaron ni quedan aprobados por la validación/merge de PR #29.

**Límites vigentes:** la validación del probe user-manager no autoriza system-manager, listener persistente, despliegue, unidades de producción, cambios del host, usuarios, grupos, permisos, privilegios, apertura de SQLite, provisioning ni operaciones administrativas. Socket activation sobre filesystem continúa suspendida por la colisión observada. Las decisiones de transporte y cualquier cambio de autoridad requieren evidencia y aprobación explícita del propietario.

---

## 1. Visión del proyecto

Atlas es un entorno personal de asistencia, coordinación y automatización de proyectos. Debe permitir consultar información, conservar contexto útil y delegar trabajo a componentes, agentes y herramientas sin concederles autoridad ilimitada.

Principios no negociables:

- **Seguridad por defecto:** denegar cuando falten identidad, contexto, autorización o evidencia.
- **Mínimo privilegio:** conceder únicamente las capacidades necesarias.
- **Aislamiento:** separar propietario, proyectos, entornos, memorias y consumidores.
- **Mediación:** las operaciones protegidas pasan por la frontera responsable; el modelo no ejecuta acciones por producir texto.
- **Trazabilidad:** correlacionar solicitud, decisión, cambio y resultado.
- **Recuperación verificable:** no recuperar operaciones protegidas a partir de datos estructurales no autenticados.
- **Portabilidad:** mantener los dominios desacoplados de proveedores e infraestructura cuando sea posible.
- **Control humano:** las decisiones sensibles y no delegables permanecen bajo control del propietario.

Atlas no es todavía la plataforma autónoma completa de esta visión. La consola conversacional local con Ollama y la persistencia de conversaciones son funcionales; buena parte de la infraestructura de identidad, autoridad, delegación, memoria y operaciones administrativas está implementada por etapas, pero no toda está conectada a un runtime de extremo a extremo.

## 2. Reglas de trabajo acordadas

Estas reglas gobiernan todas las sesiones futuras:

1. **Trabajar directamente en GitHub.** Leer documentación, inspeccionar código, comparar ramas, crear/editar archivos y publicar commits mediante la integración de GitHub.
2. **No usar ChatGPT Work.** No cambiar a Work ni usar su navegador/entorno para estas tareas.
3. **No ejecutar pruebas desde GitHub ni durante la edición remota.** GitHub es el entorno de lectura, revisión, edición y documentación; no es el entorno de validación.
4. **Debian es el único entorno de pruebas del propietario.** El propietario ejecuta allí los comandos acordados y comparte resultados. No declarar una fase validada hasta revisar esa evidencia.
5. **No afirmar que se ejecutaron pruebas** por haber leído tests, CI, commits o documentación. Distinguir siempre: implementado, documentado, pendiente de validación y validado por el propietario.
6. **Inspeccionar antes de modificar.** Leer el estado de la rama, los archivos relevantes, sus diferencias con la base y la documentación normativa antes de editar.
7. **No modificar `main` directamente.** Trabajar en la rama de trabajo indicada; respetar la jerarquía de ramas y los PR existentes. No hacer merge ni cambiar el destino de un PR sin decisión explícita.
8. **No cambiar contratos aprobados, invariantes de seguridad ni decisiones funcionales silenciosamente.** Si aparece una decisión nueva, presentar el problema, las alternativas relevantes y una recomendación; esperar aprobación cuando afecte comportamiento, autoridad o arquitectura.
9. **Cambios pequeños y trazables.** Evitar rehacer componentes funcionales. Cada incremento debe incluir implementación necesaria, pruebas que el propietario ejecutará y documentación actualizada.
10. **Mantener el estado del proyecto actualizado.** Al cerrar cada incremento actualizar este documento y el documento canónico afectado (por ejemplo `docs/status-current.md`, roadmap o diseño). Registrar commit, rama, validación exacta, pendientes y siguiente paso.
11. **No desplegar ni tocar el host por inferencia.** Cambios en usuarios, grupos, sudoers, PAM, systemd, Docker, permisos, servicios o bases reales requieren diseño, revisión y aprobación explícitos.
12. **No tratar la presencia de una interfaz, puerto, test o adaptador como prueba de capacidad operativa completa.**

### Formato de cada ciclo de trabajo

- Estado inicial: rama, HEAD, base, PR y working tree conocido cuando aplique.
- Documentos/contratos que gobiernan el cambio.
- Objetivo acotado y exclusiones.
- Inspección de archivos y diferencias en GitHub.
- Implementación/documentación en la rama autorizada.
- Commit(s) y enlaces a los archivos/PR.
- Comandos exactos para Debian.
- Resultado recibido del propietario y clasificación: PASS / FAIL / pendiente.
- Actualización del estado y siguiente paso único.

## 3. Repositorio y estado GitHub observado

> **Snapshot histórico superado:** la tabla y las referencias de rama/PR de esta sección describen un corte anterior al merge de PR #28 y al PR #29. Se conservan como historial de la evolución; no deben usarse como estado operativo actual. Consultar «Estado operativo vigente» al inicio de este documento.

Repositorio: `yon30c/atlas`; rama predeterminada: `main`.

### Ramas relevantes al corte

| Rama | HEAD | Relación / función |
|---|---|---|
| `main` | `e9c36dad2061b1c4786d1e1447309e916675a971` | Base estable observada; no modificada por este trabajo. |
| `test/authority-admin-systemd-activation` | `f96db3f8dc55fab282b084a940b152d0cdeac545` | Base del PR; 26 commits por delante de `main`, 0 por detrás en la comparación consultada. |
| `work/authority-admin-protocol-contract-alignment` | `87fde61cf2ebbef7e5d72e00ffeebb369f46c2d2` | HEAD observado al iniciar la revisión final; 94 commits por delante de `test/...`, 0 por detrás. Los commits documentales de cierre posteriores pueden mover este SHA. |
| PR #28 | Draft / abierto | “Alinear IPC administrativo con atlas-admin/1 y completar ping”; head `work/...`, base `test/...`; 9 archivos cambiados. No está integrado. |

La rama de trabajo actual se deriva de la rama de pruebas, que a su vez se deriva de `main`. Por tanto, **no comparar la rama de trabajo solo con `main` para decidir qué contiene PR #28**: revisar también la comparación `test/...` → `work/...` y el PR.

El SHA de la rama de trabajo de la tabla es una observación al inicio de la revisión final del 19 de noviembre de 2026, no una referencia inmutable: volver a consultar el PR y la rama al iniciar cada sesión. La comparación consultada confirmó que la rama `work/...` está 94 commits por delante y 0 por detrás de `test/...`; no comparar PR #28 solo contra `main`.

### Cambios recientes de main

- PR #21 integró la composición compartida de almacenamiento SQLite de autoridad (`5deb6bf1...`).
- PR #22 integró el diseño de operaciones administrativas de autoridad local; HEAD actual observado de `main`: `e9c36dad...`.
- `docs/status-current.md` aún conserva como referencia de código `5deb6bf`, por lo que debe reconciliarse al actualizar el estado canónico. No presentar el prototipo IPC de las ramas como integrado en main.

## 4. Estado funcional y arquitectura

### Base conversacional

- Consola local ejecutable mediante `python -m atlas`.
- Integración con Ollama local, streaming y modo offline informativo.
- Persistencia SQLite de conversaciones, recuperación de conversación activa, administración, exportación JSON y backup cifrado con verificación/restauración.
- La consola no es un shell y no dispone de acceso general a archivos, SQL, Docker ni contenedores.

### Identidad, autenticación, CAM y delegación

- Persistencia canónica de USER, AGENT, Project, Environment, Grants, asociaciones Project–Environment y Workspaces.
- Primitivas de autenticación nativa con Argon2id, autenticadores, proofs de un solo uso y autoridades separadas de autenticación e identidad.
- Servicios de identidad verificada USER/AGENT y revalidación transaccional.
- Identidad AGENT, binding nativo, delegaciones explícitas emitidas/revocadas por el propietario y evidencia verificada de corta duración.
- Renovación delegada de Grants bajo CAM y lifecycle de asociaciones con CAS y ledger.
- La infraestructura no equivale a login desplegado ni a runtime AGENT habilitado.

### Autoridad SQLite compartida

- Existe `SQLiteDatabase`, `SQLiteUnitOfWork` y composición `SQLiteLocalAuthorityUnitOfWorkFactory`.
- La composición compartida de autoridad fue integrada en PR #21.
- La misma UoW permite compartir la transacción entre repositorios/servicios autorizados.
- La composición no crea archivos, no inicializa SQLite, no aplica migraciones y no demuestra que exista un runtime principal conectado.
- La separación de writer lifecycle evita entregar la capacidad de transición a repositorios generales; los límites siguen siendo de proceso Python, no un sandbox frente a código arbitrario en el mismo proceso.

### Memory Engine

- Dominio, Gateway, consistencia, journal, checkpoints, recuperación local y reducers implementados parcialmente.
- Persistencia durable del contenido Memory, autoridad protegida completa, egress con fencing real y Forget de extremo a extremo siguen pendientes.
- El Recovery Gate debe permanecer cerrado hasta completar bootstrap, autoridad compuesta, recuperación y validación requeridos.
- El Memory Engine aún no ha demostrado independencia ejecutable fuera del paquete/composición Atlas.

### Skills, agentes y automatización

- Skills Manager, Scheduler/Task Manager y runtime integrado de agentes/herramientas siguen pendientes.
- Las Skills externas deberán pasar por procedencia, análisis de código/dependencias, declaración y revisión de permisos, aprobación explícita, instalación controlada, aislamiento según riesgo, auditoría, actualización controlada y desactivación/eliminación.
- Ninguna Skill puede elevar sus propios permisos.
- No conectar herramientas reales al modelo sin contratos, autorización y mediación explícitos.

## 5. Línea de trabajo reciente: operaciones administrativas de autoridad (Fase 2.5)

### Diseño normativo

Documento principal: `docs/design/local-authority-administrative-operations-design.md`.

Principios:
- Operador humano, frontend privilegiado y servicio ejecutor son identidades/fronteras separadas.
- El frontend privilegiado no abre SQLite, no recibe rutas de DB y no ejecuta SQL ni comandos genéricos.
- Las escrituras SQLite deben ocurrir bajo UID/GID dedicado `atlas-runtime`, sin root ni capabilities recuperables.
- El servicio vuelve a validar invariantes dentro de la transacción.
- Operaciones mutables usan operation ID, digest de intención, idempotencia y resolución explícita de resultados ambiguos.
- Una sola instancia `SQLiteDatabase` y UoW compartida por transacción.
- Sin endpoints HTTP, consola conversacional, plugins, Skills o AGENT para estas operaciones.
- El CLI de provisioning existente que abre SQLite como EUID 0 **no es apto para la futura DB principal** y no debe ejecutarse contra ella.
- El socket Unix es candidato experimental, no mecanismo aprobado para producción.

### Catálogo cerrado `atlas-admin/1`

El contrato acordado contiene exactamente siete operaciones; no añadir alias, batch, extensiones dinámicas ni ejecución genérica:

1. `authority.ping`
2. `authority.diagnose`
3. `authority.migrations.plan`
4. `authority.operation.status`
5. `authority.initialize`
6. `authority.migrations.apply`
7. `authority.project_environment.provision`

En la rama de trabajo actual solo `authority.ping` está implementada. Las otras seis se reconocen como nombres del catálogo, pero se rechazan con `OPERATION_DENIED`. Los nombres fuera del catálogo reciben `UNKNOWN_OPERATION`.

### Rama IPC actual

PR #28 y rama `work/authority-admin-protocol-contract-alignment`:

- Alineación con envelope exacto `protocol: "atlas-admin/1"`.
- Request máximo 16 KiB; response máximo 64 KiB.
- Validación estricta de UTF-8/JSON, claves duplicadas, campos exactos, números finitos, profundidad máxima 16 y UUIDv4 canónico.
- Códigos estables de rechazo; respuestas `rejected` cuando es seguro responder.
- Peer no autorizado, truncamiento, ancillary prohibido o desconexión: cierre sin respuesta.
- Timeouts independientes de lectura/escritura, default 5 s y máximo 60 s.
- Transporte `AF_UNIX/SOCK_SEQPACKET`, credenciales de peer obtenidas mediante `SO_PEERCRED` antes de leer el paquete, una solicitud por conexión.
- `authority.ping` informa únicamente versión de protocolo, versión de servicio y disponibilidad del handler. No abre SQLite ni inspecciona el filesystem de la DB.
- No hay listener persistente, daemon ni activación systemd implementados por este PR.
- La auditoría de contrato está en `docs/design/local-authority-admin-ipc-contract-audit.md`; el prototipo está documentado en `docs/design/local-authority-admin-ipc-prototype.md`.

### Estado de validación de PR #28

La descripción actual del PR reporta:
- Pruebas específicas IPC: 27/27 OK antes del último ajuste.
- `python -m compileall -q src tests`: correcto.
- `git diff --check`: correcto.
- Suite completa: 1.583 ejecutadas, 1 omitida y 2 errores iniciales en `test_platform_admin_ipc_filesystem.py`, debidos a expectativas antiguas del envelope experimental.
- Se actualizaron esas expectativas para `atlas-admin/1`, respuesta ping `completed` y desconexión `AdminPeerDisconnected`.
- **Validación completada por el propietario en Debian 13:** la suite completa reportó `Ran 1583 tests in 34.367s` y `OK (skipped=1)`: 1.583 ejecutadas, cero fallos, cero errores y una omitida. Esto confirma que desaparecieron los dos errores previos de `test_platform_admin_ipc_filesystem.py` tras alinear sus expectativas con `atlas-admin/1` y `AdminPeerDisconnected`. La evidencia fue comunicada por el propietario; no se ejecutaron pruebas desde GitHub. La auditoría `docs/design/local-authority-admin-ipc-contract-audit.md` registra el resultado. **Pendiente:** revisión final de seguridad/diff y aprobación explícita antes de integrar; PR #28 permanece Draft.

La rama base `test/authority-admin-systemd-activation` contiene el prototipo de socket activation en entorno de pruebas aislado. No equivale a instalación ni activación del servicio Atlas en el host. El diseño del lifecycle del listener sigue siendo propuesta y exige pruebas adversariales; no se deben tocar las unidades/servicios existentes.

## 6. Restricciones de seguridad y alcance

- No abrir ni modificar la DB principal real durante esta fase.
- No inicializar ni provisionar un administrador real ni una asociación real.
- No ejecutar migraciones reales ni activar Recovery Gate.
- No crear/modificar usuarios, grupos, sudoers, PAM, systemd, SSH, Docker, permisos o servicios del host sin decisión y plan aprobados.
- No reutilizar el UID de desarrollo/operador como identidad de servicio.
- No asumir que UID 0/TTY demuestra identidad humana; registrar la procedencia como evidencia técnica limitada.
- No presentar `SO_PEERCRED` como autorización de dominio: identifica al peer del sistema operativo, no concede autoridad Atlas.
- No permitir que el modelo, una Skill o un agente invoque SQL, shell o una operación administrativa genérica.
- No relajar controles para hacer pasar pruebas ni ocultar errores de la suite.
- No declarar producción, seguridad completa, atomicidad distribuida o anti-rollback externo sin evidencia específica.

## 7. Próximo paso acordado

**Realizar la revisión final de seguridad y del diff del PR #28**, manteniéndolo en Draft hasta completar esa revisión y recibir aprobación explícita para integrar. La suite completa ya fue validada por el propietario en Debian 13: 1.583 tests, `OK (skipped=1)`, 34.367 s.

Comandos previstos por la documentación de la rama:

```bash
git status --short --branch
git log -1 --oneline

python -m unittest -v tests.unit.test_platform_admin_ipc
python -m compileall -q src tests
git diff --check

# Después, ejecutar la suite completa con el mecanismo de discovery
# ya utilizado y validado en este checkout de Debian.
```

La suite completa ya fue ejecutada y reportada por el propietario: `Ran 1583 tests in 34.367s` / `OK (skipped=1)`. La corrección de expectativas filesystem está validada por esa ejecución. El siguiente trabajo es revisión final del PR y de los límites de seguridad. No avanzar a listener/daemon, operaciones administrativas reales ni merge sin revisión y aprobación explícita.

## 8. Fuentes que deben releerse al iniciar una sesión

Leer primero, desde la rama activa y directamente en GitHub:

1. `README.md` — visión y alcance general.
2. `docs/status-current.md` — estado canónico (verificar corte/HEAD porque puede estar atrasado respecto a main).
3. `docs/roadmap.md` y `docs/functional-test-roadmap.md` — secuencia de producto.
4. `docs/architecture.md` y `docs/functional-architecture-map.md` — composición y límites.
5. `docs/design/local-authority-storage-operational-contract.md` — contrato operativo de almacenamiento.
6. `docs/contracts/local-authority-admin-ipc-atlas-admin-1.md` — fuente normativa única del protocolo y especificaciones individuales del catálogo.
6. `docs/design/local-authority-administrative-operations-design.md` — diseño/catálogo de operaciones.
8. `docs/design/local-authority-admin-ipc-contract-audit.md` y `docs/design/local-authority-admin-ipc-prototype.md` — estado IPC actual.
9. `docs/design/local-authority-admin-listener-lifecycle.md` — lifecycle propuesto; no aprobado.
10. `docs/design/ME-D4J-sqlite-unit-of-work.md` — evolución y límites de UoW/Recovery Gate.
11. Documentos I3-2B/7B pertinentes cuando se trabaje sobre identidad, Platform Admin o lifecycle.

Al iniciar cada sesión, volver a consultar ramas, HEADs, PRs, comparación con base y contenido real de los documentos. Este archivo es una guía de contexto, no reemplaza los contratos normativos ni la inspección del estado vivo de GitHub.


---

## 9. Continuación de revisión de seguridad — 2026-11-19

Esta sección prevalece sobre los SHA y recuentos de commits históricos indicados en §3; al iniciar una sesión nueva, volver a consultar GitHub.

- PR #28 continúa abierto y en Draft, con base `test/authority-admin-systemd-activation`; no está integrado.
- La rama de trabajo es `work/authority-admin-protocol-contract-alignment`. En la revisión se observaron 24 commits sobre la base y cero detrás.
- El propietario confirmó en Debian 13 la suite completa previa: 1.583 tests, `OK (skipped=1)`, cero fallos y cero errores. Esta evidencia corresponde al estado anterior a la corrección adicional descrita abajo.
- La revisión del decoder encontró un caso no cubierto: un literal entero JSON de más de 4.300 dígitos puede hacer que `json.loads` lance `ValueError` por el límite de conversión de enteros de Python, escapando del rechazo protocolario.
- Corrección publicada: `decode_admin_request` captura `ValueError` y `RecursionError` y los convierte en `INVALID_JSON`. Se añadió una prueba con un entero de 5.000 dígitos y se actualizó la auditoría IPC y el documento del prototipo.
- **Validación de esta corrección:** pendiente. No atribuir el resultado anterior de 1.583 tests a este cambio nuevo.
- No se implementó listener, daemon, socket activation, acceso SQLite ni ninguna de las seis operaciones administrativas no habilitadas.

### Siguiente acción única

El propietario debe actualizar su checkout desde la rama remota de trabajo, ejecutar primero la prueba focalizada y después la suite completa. Solo tras recibir el resultado se continúa la revisión final del diff. Mantener PR #28 en Draft; no hacer merge ni tocar `main`.

### Resultado de validación posterior y corrección del request_id — 2026-11-19

- El propietario ejecutó la suite tras la primera corrección de enteros extremos: 1.584 tests, FAILED (failures=1, skipped=1).
- Falló únicamente test_rejects_integer_literals_exceeding_python_conversion_limit: el código de rechazo fue correctamente INVALID_JSON, pero request_id resultó None en vez del UUIDv4 válido del sobre.
- Causa: capturar ValueError alrededor de json.loads impide la excepción no controlada, pero aborta el parseo antes de que el decoder pueda extraer el identificador.
- Corrección publicada en la rama: parse_int convierte enteros normales; cuando Python rechaza un literal por el límite de conversión, devuelve un sentinel privado. El decoder termina de construir la estructura, recupera y valida request_id, y rechaza el sentinel como INVALID_JSON. El sentinel nunca puede llegar a una solicitud aceptada. No se modifica el límite global de Python.
- Estado de la segunda corrección: pendiente de validación local Debian. No considerar validado el caso ni la suite de 1.584 tests.
- Siguiente acción: ejecutar primero la prueba focalizada test_rejects_integer_literals_exceeding_python_conversion_limit, luego el módulo IPC y finalmente la suite completa. Mantener PR #28 en Draft; no merge ni cambios en main.

---

## 10. Fuente normativa consolidada de atlas-admin/1 — 2026-11-18

Se creó `docs/contracts/local-authority-admin-ipc-atlas-admin-1.md` como fuente normativa única del protocolo IPC administrativo.

Reglas consolidadas:
- Envelope exacto `protocol/request_id/operation/payload`; protocolo `atlas-admin/1`, UUIDv4 canónico.
- Transporte de prototipo `AF_UNIX/SOCK_SEQPACKET`, una solicitud y como máximo una respuesta por conexión; peer kernel `SO_PEERCRED` antes de leer.
- Request 16 KiB; response 64 KiB; profundidad JSON 16; timeout independiente de lectura/escritura, 5 s por defecto y 60 s máximo.
- JSON UTF-8 estricto, claves duplicadas/campos desconocidos/valores no finitos rechazados; truncamiento y ancillary data prohibidos.
- Envelope de respuesta con `protocol`, `request_id`, `status`, `code`, `summary`, `result`, `audit_ref`.
- Estados normativos cerrados: `completed`, `rejected`, `pending`, `unknown`.
- Catálogo cerrado de siete operaciones. `authority.ping` está implementada en el prototipo. Las otras seis cuentan ahora con especificaciones individuales trasladadas desde el diseño aprobado: payloads, precondiciones, resultados, efectos y restricciones; permanecen sin implementar y deshabilitadas.
- La allowlist de UID es configuración explícita del caller; `SO_PEERCRED` no es identidad humana ni autorización Atlas. No se aprueba aquí UID de producción, listener persistente ni systemd.
- Los límites 16/64 KiB sustituyen expresamente la propuesta anterior de 64 KiB para request en el diseño administrativo.

Documentos subordinados alineados:
- `docs/design/local-authority-administrative-operations-design.md`: diseño de dominio; ya no es fuente del envelope ni del catálogo IPC completo.
- `docs/design/local-authority-admin-ipc-contract-audit.md`: auditoría descriptiva; se eliminaron referencias normativas erróneas a §§10.5/11/15 del contrato raíz.
- `docs/design/local-authority-admin-ipc-prototype.md`: descripción de implementación; referencia el contrato §7 para el envelope.
- `docs/design/local-authority-admin-listener-lifecycle.md`: continúa siendo diseño separado y no aprobado para despliegue.

**Validación:** no se ejecutaron pruebas durante la edición documental. La suite 1.583/1 omitida es evidencia histórica anterior a la corrección final del decoder; esa corrección permanece pendiente de validación local Debian. No declarar el HEAD actual validado.

**Siguiente paso:** revisar la coherencia final de referencias/citas normativas y actualizar el estado/PR para que la nueva fuente sea visible, sin habilitar operaciones adicionales ni avanzar a despliegue.


---

## 11. Contratos individuales consolidados — 2026-11-18

Se recuperaron las especificaciones aprobadas previamente para las siete operaciones y se incorporaron en `docs/contracts/local-authority-admin-ipc-atlas-admin-1.md`, §§9.1–9.10.

- Lecturas: `authority.ping`, `authority.diagnose`, `authority.migrations.plan`, `authority.operation.status`. No mutan estado de dominio ni crean DB/ledger/sidecars/directorios/archivos. `operation.status` recibe `operation_id` solo como identificador de consulta.
- Mutaciones: exactamente `authority.initialize`, `authority.migrations.apply`, `authority.project_environment.provision`. Requieren `operation_id` UUIDv4, `reason` normalizado de 1–500 caracteres, `operator_evidence`, TTY foreground y confirmación tipada/exacta en frontend.
- Idempotencia: mismo operation ID + digest canónico devuelve resultado registrado; mismo ID con intención distinta => `IDEMPOTENCY_CONFLICT`. Commit no demostrable => `unknown/RESULT_UNKNOWN`, resolver mediante `authority.operation.status`.
- `diagnose`: perfiles `quick` y `deep`; ruta solo de configuración protegida; resultados PASS/FAIL/UNKNOWN/NOT_APPLICABLE; nunca repara ni muta.
- `migrations.plan`: payload vacío; DB/ledger/manifiesto read-only; plan ordenado con digest; historial divergente => BLOCKED.
- `operation.status`: payload con operation ID; solo ledger read-only; COMMITTED_EXACT / NOT_COMMITTED / UNKNOWN.
- `initialize`: bootstrap exclusivo de DB nueva, frase `INITIALIZE <canonical-database-name>`; no acepta ruta y no borra automáticamente restos parciales.
- `migrations.apply`: forward-only, plan/digest revalidado, frase `MIGRATE <expected_current_version> -> <target_version>`; ledger schema + evento administrativo en el mismo commit.
- `project_environment.provision`: crea solo asociación inicial ACTIVE/revision 1, frase `PROVISION <project_id> -> <environment_id>`; no crea ni modifica Project/Environment/USER/AGENT/Grant u otros recursos.
- El contrato especifica los detalles de comportamiento recuperados, pero §9.11 deja explícitos cierres de representación pendientes: esquema campo por campo de `operator_evidence`, normalización de `reason`, gramáticas canónicas de IDs/versiones/digests, esquemas completos de resultados y tabla exhaustiva de códigos/mapeo de estados. No inventar estos detalles.
- Solo ping está implementada; las otras seis permanecen deshabilitadas. La incorporación documental no autoriza ejecución real, listener, systemd ni acceso a la DB real.

No se ejecutaron pruebas en esta actualización. La corrección final del decoder continúa pendiente de validación local Debian. PR #28 permanece Draft.


---

## 12. Cierre de semántica y representación de operator_evidence — 2026-11-19

La revisión cerró primero la semántica y frontera de confianza de los cinco elementos de evidencia: UID real observado, UID efectivo del frontend, TTY/sesión, timestamp de autorización y alcance confirmado. Todos son declaraciones no confiables del frontend; no sustituyen `SO_PEERCRED`, identidad Atlas ni autorización de dominio.

La representación JSON se aprobó posteriormente según las decisiones expresas del propietario y quedó incorporada en el contrato normativo, §9.11.2. La subsección §9.11.1 conserva las restricciones semánticas y de confianza.

**Estado actual:** estructura y tipos JSON de `operator_evidence` aprobados; la normalización canónica de `reason` también quedó aprobada y documentada en §9.11.3 del contrato. Siguen pendientes las gramáticas canónicas de otros valores, esquemas completos de resultados y mapeo exhaustivo de códigos/estados. Esto no aprueba implementación ni despliegue.

## 13. Revisión y aprobación del esquema operator_evidence — 2026-11-19

**Contrato normativo actualizado:** `docs/contracts/local-authority-admin-ipc-atlas-admin-1.md`, §§9.11.1–9.11.2.

Decisiones del propietario:
- TTY/sesión: conservar los cuatro campos (`terminal_device`, `session_id`, `process_group_id`, `foreground_process_group_id`).
- UID: `operator_real_uid` y `frontend_effective_uid` admiten cualquier entero JSON no negativo; no se exige UID 0 ni se concede autorización por el valor.
- Alcance: `reason` se incluye también en `confirmed_scope` y debe coincidir exactamente con el `reason` del payload.

Esquema aprobado:
- `operator_evidence` tiene exactamente cinco propiedades obligatorias no anulables: `operator_real_uid`, `frontend_effective_uid`, `tty_session`, `authorized_at`, `confirmed_scope`.
- `tty_session` contiene exactamente los cuatro campos acordados. `terminal_device` es cadena UTF-8 no vacía, ruta absoluta, sin NUL y máximo 256 bytes; los tres IDs de sesión/grupos son enteros positivos representables por el tipo PID del sistema operativo. Ambos UID son enteros no negativos representables por el tipo UID del sistema operativo.
- `authorized_at` usa UTC estricto `YYYY-MM-DDTHH:MM:SS.ffffffZ`, generado después de la aceptación de confirmación y antes de transmitir.
- `confirmed_scope` tiene un esquema exacto por mutación: initialize incluye operación, nombre canónico de DB y motivo; migrations.apply incluye operación, versiones, digest y motivo; provision incluye operación, project ID, environment ID y motivo.
- El campo `operation` debe coincidir con el envelope. Los valores de alcance y el motivo deben coincidir exactamente y por tipo con su fuente autoritativa: payload para migrations.apply/provision, configuración protegida y frase de confirmación para initialize. No se permite coerción ni normalización oportunista.
- `confirmation_phrase` permanece en el payload y se valida por separado; no se duplica en `confirmed_scope`.

**Criterio de confianza importante:** el servicio puede validar la coherencia estructural declarada —incluida la igualdad entre process group y foreground process group—, pero no puede demostrar solo con esos valores que el frontend observó realmente el TTY foreground. La comprobación local de terminal, sesión, grupos de proceso y foreground corresponde al frontend privilegiado. La evidencia no es autenticación fuerte, prueba de presencia humana ni autorización de dominio.

**Pendiente, sin bloquear el cierre estructural:** esquemas completos de resultados y tabla exhaustiva de códigos/mapeo status-code. Las gramáticas canónicas de IDs, nombre de DB, versiones y representación textual del digest quedaron aprobadas posteriormente y se registran en §9.11.4. La serialización canónica del plan que alimenta SHA-256 sigue pendiente.

**Alcance del cambio:** documentación únicamente. No se modificó código ejecutable ni se ejecutaron pruebas. Las seis operaciones administrativas no implementadas continúan deshabilitadas; solo `authority.ping` está implementada. PR #28 sigue Draft y sin merge. No se aprobó listener persistente, systemd, UID de producción, acceso real a SQLite ni ejecución de mutaciones.

**Siguiente paso recomendado:** especificar la serialización canónica exacta del plan para `plan_digest`; después cerrar esquemas completos de resultados y mapeo status-code, sin habilitar operaciones.


---

## 14. Aprobación de la normalización canónica de reason — 2026-11-19

El propietario aprobó expresamente la propuesta de normalización de `reason`, incluida la ampliación del rechazo de controles Unicode para cubrir C1 además de C0 y DEL. La regla normativa completa está en el contrato `atlas-admin/1`, §9.11.3.

Decisión aprobada:
- Entrada Unicode válida; sin NFC/NFD/NFKC/NFKD.
- Rechazo de todos los caracteres Unicode de categoría general `Cc` (incluidos C0, DEL y C1); no se convierten controles en espacios.
- Cada secuencia de Unicode `White_Space` se colapsa a un espacio ASCII `U+0020`, y se eliminan espacios iniciales/finales.
- Resultado entre 1 y 500 puntos de código Unicode inclusive.
- Frontend prepara y confirma el valor canónico; servicio rechaza entradas no canónicas sin corrección silenciosa.
- `confirmed_scope.reason` coincide carácter por carácter con `payload.reason`; el digest de idempotencia usa ese valor canónico exacto.
- La regla no altera motivos históricos y no extiende el rechazo a categorías como `Cf` sin aprobación separada.

**Alcance:** documentación únicamente. No se modificó código ejecutable ni se ejecutaron pruebas. Las seis operaciones administrativas no implementadas continúan deshabilitadas; solo `authority.ping` está implementada. PR #28 permanece Draft y sin merge.

**Siguiente paso:** especificar las gramáticas canónicas restantes de IDs, nombre de DB, versiones y digest. Cada gramática debe revisarse contra los modelos y contratos existentes antes de proponerla.


## 14.1 Aprobación de gramáticas canónicas IPC — 2026-11-19

El propietario aprobó la recomendación de gramáticas canónicas para los valores administrativos restantes. La fuente normativa es `docs/contracts/local-authority-admin-ipc-atlas-admin-1.md`, §9.11.4.

- `project_id` y `environment_id`: ASCII lowercase, dígitos y guion; 1–128 caracteres; primer y último carácter alfanumérico; regex `^[a-z0-9](?:[a-z0-9-]{0,126}[a-z0-9])?$`. Sin normalización ni corrección silenciosa. Siguen siendo IDs opacos y deben resolverse contra registros canónicos.
- `canonical_database_name`: literal exacto `authority.sqlite3`, derivado por el servicio de configuración protegida; no es un selector de ruta del cliente.
- Versiones de migración: enteros JSON estrictos (no bool/float/string), rango 1..`2^63-1`; `target_version > expected_current_version`; sin coerción ni notación alternativa en la representación JSON canónica.
- `plan_digest`: SHA-256 expresado como 64 caracteres hexadecimales ASCII en minúsculas, sin prefijo. Payload, alcance confirmado y digest recalculado deben coincidir exactamente.

**Compatibilidad:** la gramática IPC no modifica retroactivamente los tipos de dominio ni registros históricos. Antes de habilitar provisioning, debe comprobarse que los IDs existentes cumplen la gramática; no renombrar ni migrar automáticamente.

**Pendiente:** la serialización canónica exacta del contenido del plan antes de calcular SHA-256 no quedó decidida. También siguen pendientes los esquemas completos de resultados y la tabla exhaustiva de códigos/mapeo status-code. Por ello `authority.migrations.apply` y las demás operaciones no implementadas continúan deshabilitadas.

**Alcance:** documentación únicamente. No se modificó código ejecutable ni se ejecutaron pruebas. Solo `authority.ping` está implementada. PR #28 permanece Draft y sin merge; no se aprobó listener persistente, systemd, UID de producción, acceso real a SQLite ni ejecución de mutaciones.

**Siguiente paso:** definir la serialización canónica del plan/digest, contrastándola con la representación determinista existente en Atlas sin introducir incompatibilidad ni ampliar el payload.


## 15. Revisión de integridad documental de gramáticas IPC — 2026-11-19

Se corrigió y verificó la incorporación de §9.11.4 en el contrato normativo. La revisión confirmó una sola cabecera del documento y una sola sección §9.11.4; la expresión regular quedó completa, el tratamiento de guiones consecutivos está explícito y la referencia de `reason` en `confirmed_scope` quedó alineada con §9.11.3.

**HEAD de la rama observado antes de esta actualización:** `fbc0fba60f225fbdd6a30bcabc0537f38b090946`. Este SHA identifica el estado revisado, no el commit que añade esta sección de contexto.

**Estado de la rama:** PR #28 abierto, Draft y sin merge. No se modificó `main`.

**Validación:** no se ejecutaron pruebas ni se modificó código ejecutable. La revisión fue documental y de integridad del texto publicado. La suite reportada previamente no valida los commits documentales actuales ni la corrección del decoder pendiente.

**Siguiente paso:** definir la serialización canónica exacta del plan para `plan_digest`, revisando los mecanismos deterministas ya existentes en Atlas; después cerrar esquemas completos de resultados y mapeo de códigos/estados.


## 16. Cierre de canonicalización, resultados y códigos IPC — 2026-11-19

Esta sección prevalece sobre los pendientes y siguientes pasos históricos de §§12–15. El contrato normativo `docs/contracts/local-authority-admin-ipc-atlas-admin-1.md` pasó a revisión 1.1 sin cambiar el identificador wire `atlas-admin/1` ni ampliar las siete operaciones.

**Último HEAD de contrato revisado antes de esta actualización:** `4305c5bf712642a8deb77751cf9db7167d127d8d`.
**HEAD de la rama observado al registrar este contexto:** `5d2427426da49ab897d98c7ddb84ed898075bbb6`.

### 16.1 Serialización y digest

- `plan_digest` se calcula sobre la proyección exacta `atlas-admin-migration-plan` de §9.11.5, serializada mediante `atlas.memory.local_auth.canonical_json_bytes` (canonical JSON v1) y SHA-256 lowercase.
- La proyección fija protocolo, nombre lógico canónico de DB, versiones y migraciones pendientes ordenadas con sus nombres/checksums. Excluye timestamps, rutas físicas, datos de operador y datos de transporte.
- Un plan BLOCKED devuelve `plan_digest=null`. Un plan APPLICABLE sin migraciones puede tener digest con current=target y array vacío, pero no se puede aplicar.
- El digest de intención de mutación es independiente (`atlas-admin-operation-intent`, §9.11.6). Incluye campos semánticos y `reason`; excluye operation ID, request ID, frase de confirmación y evidencia de cada intento. La autoridad lo calcula para idempotencia.

### 16.2 Resultados y códigos

- §9.12 define esquemas exactos de `result` para las siete operaciones, incluidos arrays de checks/migraciones, resultados discriminados de `authority.operation.status`, timestamps UTC y referencias de auditoría.
- §10.4 cierra códigos de dominio y su mapeo a `status/code`. Los códigos de transporte/protocolo existentes permanecen en §10.1–10.2.
- Las siete operaciones son síncronas en esta revisión; ninguna emite `pending`. `authority.operation.status` puede devolver `operation_state=UNKNOWN` dentro de un envelope `completed/OK` cuando la consulta sí pudo determinar que el resultado subyacente no es demostrable.
- Una mutación solo responde `completed/OK` tras commit durable demostrado. Si el commit es incierto responde `unknown/RESULT_UNKNOWN` con `result={}`. `audit_ref` de envelope es obligatorio en éxitos mutables y coincide con `result.audit_ref`.

### 16.3 Estado y límites

- Fuente normativa: contrato IPC revisión 1.1, §§9.11.1–9.11.6, §9.12 y §10.4.
- Documentación subordinada alineada: `docs/design/local-authority-admin-ipc-contract-audit.md` y `docs/design/local-authority-administrative-operations-design.md`.
- Solo `authority.ping` está implementada. Las otras seis operaciones siguen reconocidas pero denegadas/no habilitadas.
- No se modificó código ejecutable ni se ejecutaron pruebas. El resultado histórico de 1.583 tests no valida estos commits documentales ni la corrección del decoder pendiente en Debian.
- No se aprobó listener persistente, daemon, systemd, UID de producción, acceso real a SQLite, ejecución de mutaciones ni merge.

**Siguiente paso histórico al cierre documental:** revisión cruzada de consistencia y diff de seguridad; esta revisión se registra en §16.4. El siguiente paso operativo actual es que el propietario valide en Debian la corrección del decoder y la regresión de UID/GID. Mantener PR #28 en Draft y no tocar `main`.

### 16.4 Revisión adversarial de consistencia y credenciales — 2026-11-19

- Se revisaron contrato 1.1, prototipo, tests, README y documentos subordinados en el HEAD de la rama; no se ejecutaron pruebas ni workflows.
- Se corrigió la lectura de `SO_PEERCRED`: PID se interpreta como entero con signo y UID/GID como enteros unsigned de 32 bits. La allowlist rechaza UID fuera de ese rango. Se añadió una regresión para UID/GID mayores que `INT_MAX`; en ese corte aún faltaba ejecutarla. La validación posterior consta en §16.5.
- Se eliminó en §9.5 una frase ambigua sobre la comparación del digest en `authority.operation.status`: la autoridad valida coherencia interna del ledger; el cliente compara el digest devuelto con su intención local.
- Se corrigió el bloque IPC del README, que conservaba pendientes ya cerrados en revisión 1.1.
- El futuro caller/listener debe cerrar cada conexión después de una sola solicitud/respuesta; el handler no es un listener y el lifecycle permanece fuera del alcance implementado.
- No se encontraron razones para habilitar operaciones nuevas. Solo `authority.ping` continúa implementada; las otras seis permanecen denegadas. No se aprueba listener, systemd, acceso SQLite, UID de producción ni mutaciones reales.
- En ese corte, la regresión nueva y la corrección del decoder de enteros JSON extremos requerían validación focalizada y suite completa por el propietario en Debian; ambas quedaron validadas posteriormente según §16.5.

**Estado en ese corte:** revisión adversarial documental/código completada con correcciones publicadas; la validación local seguía pendiente. Este estado fue sustituido por la validación PASS registrada en §16.5.


### 16.5 Validación local posterior de la revisión adversarial — 2026-11-19

El propietario actualizó su checkout Debian mediante fast-forward hasta `aae8beda568dee6996ce603fe936085e61fd1165` y comunicó los siguientes resultados:

- Prueba focalizada: `python -m unittest -v tests.unit.test_platform_admin_ipc` — 29 tests, `OK`.
- Suite completa: `Ran 1590 tests in 36.674s`, `OK (skipped=1)`.
- Resultado de la suite completa: 1.590 ejecutadas, cero fallos, cero errores y una omitida.
- La ejecución completa incluye la corrección de decodificación `SO_PEERCRED` (PID signed, UID/GID unsigned) y la regresión de enteros JSON extremos/request_id. La evidencia fue ejecutada y comunicada por el propietario en Debian; no se ejecutaron pruebas ni workflows desde GitHub.

**Clasificación:** validación local PASS para el HEAD `aae8beda568dee6996ce603fe936085e61fd1165`, limitada a la suite de pruebas ejecutada. No equivale a auditoría de seguridad completa, prueba de despliegue ni autorización de integración.

**Límites sin cambio:** solo `authority.ping` está implementada; las otras seis operaciones continúan denegadas/no habilitadas. No hay listener persistente, daemon, systemd ni acceso administrativo real a SQLite. PR #28 permanece Draft y sin merge; no se toca `main`.

**Siguiente paso al cierre de esta actualización:** revisión final de seguridad y del diff completo del PR #28; sus resultados se registran en §16.6. Cualquier integración requiere aprobación explícita del propietario.


### 16.6 Revisión final del diff y cierre documental — 2026-11-19

La revisión final se realizó directamente en GitHub sobre los nueve archivos del PR #28, incluyendo el contrato normativo, el módulo IPC, sus dos archivos de pruebas y los documentos subordinados.

**Resultado técnico:**
- No se identificó habilitación accidental de operaciones: `_IMPLEMENTED_OPERATIONS` conserva únicamente `authority.ping`; las otras seis siguen rechazadas con `OPERATION_DENIED`.
- No se añadieron listener, loop de aceptación, socket activation, daemon, unidad systemd, acceso SQLite ni mutaciones administrativas.
- El transporte mantiene las comprobaciones de tipo de socket, `SO_PEERCRED`, allowlist, recepción acotada, rechazo de truncamiento/ancillary, JSON estricto, timeouts independientes y respuesta única.
- El resultado de ping no afirma salud de SQLite ni capacidad de operaciones de dominio.
- La separación entre evidencia declarada del frontend, credenciales kernel y autorización de dominio permanece explícita en el contrato.
- No se encontró un hallazgo que requiera cambiar código ejecutable o decisiones normativas en este PR.

**Deriva documental corregida:**
- README actualizado de 1,583 a 1,590 tests y con HEAD exacto probado.
- Auditoría y prototipo actualizados para reflejar validación local PASS.
- Contexto actualizado con el estado de ramas/PR observado, la validación y la revisión final; se corrigió una numeración duplicada §14.

**Validación:** 29 tests focalizados y 1,590 tests de suite completa comunicados por el propietario en Debian sobre el HEAD de código `aae8beda568dee6996ce603fe936085e61fd1165`. Los commits de este ciclo son documentales y no modifican código ejecutable. No se ejecutaron pruebas, compilaciones ni workflows remotos durante la revisión.

**Límites:** PR #28 permanece abierto, Draft y sin merge. La rama sigue 94 commits por delante de su base en la comparación consultada al inicio de esta revisión (la cifra puede cambiar con commits documentales). No se modifica `main`, no se cambia la base del PR y no se autoriza despliegue ni integración. Cualquier merge requiere aprobación explícita del propietario.

**Siguiente paso:** revisión/decisión del propietario sobre si desea marcar PR #28 como Ready for review o mantenerlo Draft. No se realizará ese cambio sin autorización expresa.

### 16.7 Merge de PR #28, baseline de main y auditoría de preparación del listener — 2026-11-19

**Estado confirmado por el propietario en Debian:**
- PR #28 integrado en `main`; merge commit `74fcc6461c3ad8b802ef765b9d1e8aa478dcc552`.
- Checkout local: rama `main`, `HEAD` igual a `origin/main`, árbol de trabajo limpio.
- Suite completa: `Ran 1590 tests in 34.895s`, `OK (skipped=1)`.
- Entorno: Python 3.13.5 en `.venv`.
- Esta es la línea base local validada posterior al merge. La prueba omitida no es un fallo; su identidad debe localizarse antes de atribuir cobertura a ese caso.

**Auditoría de preparación del listener (revisión estática de GitHub; sin ejecutar pruebas ni workflows):**
- `src/atlas/platform_admin_ipc.py` sigue siendo un handler de una conexión ya aceptada. No crea/bindea/escucha sockets, no ejecuta `accept()`, no crea daemon ni valida un descriptor heredado de systemd. Solo `authority.ping` está implementada.
- El diseño lifecycle conserva las invariantes de directorio confiable, no sobrescritura, rechazo de rutas stale, verificación de inode, cleanup limitado, una solicitud por conexión, límites y cierre.
- La prueba de colisión del user-manager registró en Debian systemd 257.13 que una ruta preexistente con archivo regular perdió su contenido aunque `systemctl start` devolvió éxito. El probe evita repetir ese experimento destructivo y usa una ruta ausente dentro de directorio privado. Socket activation sobre filesystem permanece no aprobada.
- Hallazgo adicional: `run_user_manager_test.py` construía un request con `version: 1` en vez de `protocol: "atlas-admin/1"` y esperaba `status: "ok"`; el handler real requiere el envelope normativo y responde `completed/OK`. La rama de trabajo `work/systemd-socket-activation-probe-contract-alignment` corrige el probe para usar y validar el contrato real. La corrección aún requiere ejecución local del propietario en Debian.
- El probe sigue limitado al systemd **user manager** y al UID del usuario que lo ejecuta. No demuestra system-manager, socket root-owned, ejecución bajo `atlas-runtime`, separación real de privilegios ni cliente administrativo privilegiado.
- No se aprueba listener propio ni socket activation. No se aprueba instalación/configuración de systemd, creación de usuarios, cambios de permisos, acceso SQLite ni mutaciones administrativas.
- Puertas abiertas: resolver la propiedad segura de la ruta del socket frente a colisiones; decidir listener propio vs activación; definir identidad/UID real del cliente; revisar TOCTOU de cleanup y hardening systemd; validar el probe corregido en Debian; diseñar y probar lifecycle/concurrencia/shutdown antes de implementar el listener.

**Próximo paso:** el propietario ejecutará el probe corregido en Debian desde la rama indicada. El resultado del probe no elimina por sí solo la puerta de colisión ni aprueba despliegue. Los estados históricos de PR/HEAD y validación de las secciones anteriores deben leerse como snapshots de su fecha; esta sección es el estado posterior al merge de PR #28.

### 16.8 Evaluación de propiedad del endpoint IPC — 2026-11-19

La auditoría de preparación separa la propiedad del endpoint del mecanismo de activación. Socket activation sobre filesystem permanece suspendida por la colisión destructiva observada en Debian systemd 257.13.

El diseño lifecycle ahora compara:
1. Listener creado por el proceso en un directorio privado preaprovisionado de `atlas-runtime`: candidato para el siguiente probe aislado, con fallo cerrado ante cualquier ruta preexistente, sin stale cleanup automático y con límites TOCTOU de cleanup documentados.
2. Socket activation systemd sobre filesystem: suspendida; no desplegar.
3. Socket abstracto AF_UNIX/SOCK_SEQPACKET: alternativa experimental; evita pathname/inode y unlink, pero carece de permisos filesystem, permite intentos de conexión local y presenta riesgo de preclaim/DoS.

No se selecciona ni aprueba transporte para producción. Próximo trabajo: diseñar probes temporales independientes para A y C, ejecutar por el propietario en Debian, comparar evidencias y solicitar decisión explícita. No usar sudo, rutas Atlas existentes, system-manager de producción ni bases de autoridad. No implementar listener persistente.


### 16.9 Validación local de PR #29 — 2026-11-21

El propietario confirmó que Debian estaba en `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`, con árbol limpio y rama sincronizada con `origin/work/systemd-socket-activation-probe-contract-alignment`. Sobre ese HEAD comunicó:

- Probe `tests/integration/systemd_socket_activation/run_user_manager_test.py`: ambos mensajes `PASS`; activación systemd user-manager, validación del descriptor, dos activaciones, ownership/mode privados y `RemoveOnStop=no` dejando cleanup del pathname al harness.
- Suite completa: `Ran 1590 tests in 34.753s` y `OK (skipped=1)`.

Esta evidencia cierra la validación local del alcance de PR #29. No demuestra comportamiento del system-manager, separación real de privilegios, seguridad frente a procesos del mismo UID/root, ni aprueba transporte o despliegue. La activación systemd sobre filesystem permanece suspendida por la colisión destructiva observada previamente. Los probes de alternativas A y C siguen pendientes y separados.


### 16.10 Integración de PR #29 — 2026-11-21

PR #29 se marcó Ready for review y se integró en `main` mediante merge commit `c4e5655c37f4d7bd21d431d1c855b8f0cb2c0d0b`. La validación local reportada por el propietario fue ejecutada sobre el HEAD de código `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`, con árbol limpio: probe systemd user-manager `PASS` (descriptor, dos activaciones, ownership/mode privados y `RemoveOnStop=no`) y suite completa `Ran 1590 tests in 34.753s`, `OK (skipped=1)`. Los commits posteriores fueron documentales; no se ha reportado una nueva ejecución de la suite sobre el merge commit.

El merge no habilita listener persistente, system-manager, separación de privilegios, acceso SQLite ni operaciones administrativas. Socket activation sobre filesystem permanece suspendida por la colisión destructiva observada. Las alternativas A y C requieren probes independientes y una decisión explícita posterior.


## Actualización — recuperación contextual de memoria personal (2026-11-29)

PR #31 conecta ahora la memoria personal SQLite con el flujo conversacional existente:

- ConversationContextProcessor recibe PersonalMemoryManager como fuente de consulta y busca recuerdos mediante hasta cinco términos no triviales del mensaje actual.
- La recuperación es léxica por subcadena, no semántica. Se limita por defecto a cinco recuerdos y 1.600 caracteres por solicitud.
- AssistantRequest.personal_memories transporta la proyección acotada hasta OllamaResponseGenerator.
- Ollama recibe los recuerdos en un mensaje system separado, identificados como datos contextuales del usuario y no como instrucciones. El prompt indica usarlos solo si son pertinentes y confirmar detalles potencialmente desactualizados.
- La misma composición de contexto se utiliza en respuestas normales y streaming.
- El modelo no recibe herramientas de escritura sobre la memoria. Guardar y olvidar siguen siendo acciones explícitas mediante /remember y /forget <id> CONFIRM.

**Validación local comunicada por el propietario:** el 2026-11-29 ejecutó 15 pruebas de test_personal_memory y test_local_console_composition; resultado OK. Las nuevas pruebas de recuperación en test_conversation_context y test_ollama_assistant se añadieron en este cambio y quedan pendientes de ejecución local. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Límites:** la búsqueda por palabras clave puede no encontrar sinónimos o paráfrasis; no es búsqueda semántica. El archivo de memoria personal aún no está incluido en el backup cifrado de conversaciones. Agenda, tareas y operaciones en lenguaje natural siguen pendientes.

## Actualización de validación — 29 de noviembre de 2026

El propietario ejecutó localmente en Debian las pruebas focalizadas de memoria personal y su integración con Ollama:

```text
Ran 39 tests in 0.036s

OK
```

La validación cubre almacenamiento, comandos, recuperación contextual, límites de contexto e integración de consola/Ollama en los módulos incluidos en la ejecución. No equivale a una ejecución de la suite completa. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

La memoria personal ya está conectada al contexto de generación normal y streaming. La captura sigue siendo explícita y el modelo no puede modificar ni borrar recuerdos.

**Siguiente incremento:** memoria operativa para tareas, citas y eventos. El diseño está en `docs/design/personal-operational-memory-mvp.md`. Los registros de agenda no se modelarán como `DomainEvent`: los primeros son mutables y representan estado futuro; los segundos son hechos inmutables de Atlas.

## Actualización vigente — memoria operativa MVP (2026-11-29)

PR #31 ya no contiene únicamente memoria personal: incorpora una primera implementación de tareas y eventos personales, todavía en comandos explícitos.

- Almacenamiento: mismo archivo privado `personal-memory.sqlite3`; tabla independiente `operational_entries`. La migración V2 se aplica junto con el historial completo de migraciones de la base.
- Modelo: `OperationalEntry`, tipos `task/event`, estados `open/completed/cancelled`, fechas con offset explícito.
- Aplicación: `OperationalMemoryManager` crea tareas/eventos, lista y consulta, completa tareas, cancela registros y reprograma eventos.
- Adaptador: `SQLiteOperationalEntryRepository`.
- Consola: `/task add`, `/tasks [all]`, `/task done`, `/task cancel`, `/event add`, `/events [all]`, `/event move`, `/event cancel`.
- Las operaciones se enrutan antes de enviar el texto a Ollama; por tanto los comandos explícitos no se interpretan como conversación.
- No hay interpretación de tareas/agenda en lenguaje natural, notificaciones, recurrencias, scheduler ni calendarios externos.
- El backup cifrado de conversaciones no incluye todavía el archivo de memoria/agenda.
- Se añadió `tests/unit/test_operational_memory.py`; validación local pendiente. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

La agenda no reutiliza `DomainEvent`: los registros operativos son mutables y representan tareas/citas futuras; `DomainEvent` sigue representando hechos inmutables de Atlas. El diseño de referencia es `docs/design/personal-operational-memory-mvp.md`.

## Actualización vigente — vencimientos naturales de tareas (2026-11-29)

PR #31, rama `work/personal-assistant-memory-foundation`, amplía la integración natural del asistente para crear tareas con vencimiento opcional.

### Implementación
- `OperationalIntent` amplía el JSON cerrado con `due_at`. Para tareas, usa `due_at` para fecha ISO-8601 literal con offset o `time_expression` para expresión relativa literal; ambos campos no pueden coexistir.
- El contrato valida que la fecha/expresión exista literalmente en el mensaje del usuario. El modelo no calcula ni inventa vencimientos.
- `RelativeDateTimeResolver.resolve_due_date` comparte la zona IANA `ATLAS_TIMEZONE`. Si la expresión solo contiene un día, se resuelve a las 23:59 de ese día local; si incluye hora explícita, se conserva.
- `ConsoleOperationalAssistant` presenta vencimiento resuelto, offset y zona cuando corresponda. La fecha queda fijada en la propuesta pendiente. Solo la confirmación afirmativa invoca `create_task(..., due_at=...)`; una negativa descarta sin escribir.
- Las fechas ISO absolutas requieren offset explícito.
- Sin `ATLAS_TIMEZONE`, la creación con vencimiento relativo falla de forma cerrada.
- No se requiere migración: `OperationalEntry.due_at`, columna SQLite y argumento `OperationalMemoryManager.create_task(..., due_at=...)` ya existían.

### Límites
- En ese corte no había filtros naturales por hora ni periodos semanales; las semanas ISO se añadieron en el incremento posterior. Notificaciones, scheduler, recurrencias y calendarios externos siguen pendientes.
- La fecha sin hora usa la convención explícita 23:59 local; no representa una notificación programada.
- La interpretación continúa limitada al catálogo cerrado y confirmación explícita.

### Validación
Se añadieron pruebas de contrato, resolución relativa, propuesta/confirmación y composición CLI. **Pendientes de ejecución local por el propietario en Debian.** No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. Las 93 pruebas comunicadas previamente validan el incremento anterior de fechas relativas para eventos, no este incremento de vencimientos de tareas.

**Siguiente paso:** el propietario actualiza la rama en Debian y ejecuta las pruebas focalizadas; no ampliar filtros temporales ni scheduler hasta revisar ese resultado.

## Actualización — consultas naturales por día (2026-11-29)

El contrato `OperationalIntent` incorpora `date_expression` opcional para acciones read-only `list_tasks` y `list_events`. La expresión debe aparecer literalmente en el mensaje original. Se admiten hoy, mañana, pasado mañana y días de semana; los periodos semanales todavía no estaban admitidos en ese corte (se añadieron en el incremento posterior). El modelo no calcula intervalos ni tiene acceso a SQLite.

`RelativeDateTimeResolver.resolve_date_range` resuelve el día en la zona IANA configurada por `ATLAS_TIMEZONE` y devuelve el intervalo semiabierto [medianoche local, medianoche del día siguiente). `OperationalMemoryManager.list` y `SQLiteOperationalEntryRepository.list` admiten `until_at` exclusivo junto con `from_at`. Se filtra por `due_at` en tareas y `starts_at` en eventos; solo estados abiertos. Sin zona horaria configurada, la consulta relativa falla de forma cerrada.

Las consultas naturales siguen siendo de solo lectura. En el incremento posterior se añadieron periodos semanales ISO; el propietario ejecutó localmente 127 pruebas en Debian y reportó `OK`, cubriendo consultas naturales por día/semana, contrato, resolver, repositorio, asistente y CLI. La finalización natural de tareas se implementó después y quedó validada localmente con 133 pruebas OK. No se ejecutaron pruebas ni workflows desde GitHub.


## Incremento PR #31 — consultas naturales por semana (2026-11-29)

Se amplía la consulta natural de agenda con periodos semanales, manteniendo el contrato cerrado y el acceso de solo lectura.

- Expresiones admitidas: «esta semana», «la próxima semana», «la proxima semana» y «la semana que viene».
- Las semanas siguen calendario ISO: comienzan el lunes a las 00:00 locales y terminan el lunes siguiente a las 00:00 (límite superior exclusivo).
- «Esta semana» incluye la semana calendario actual completa, incluso los días anteriores al momento de consulta; «la próxima semana» comienza el lunes siguiente.
- Se usa ATLAS_TIMEZONE y el intervalo se pasa al manager/repositorio existente. Tareas filtran por due_at; eventos por starts_at; solo registros abiertos.
- El modelo debe copiar literalmente la expresión completa; no calcula fechas ni obtiene acceso a SQLite. Periodos no admitidos y rangos arbitrarios siguen requiriendo aclaración.
- Los resultados se describen como correspondientes al periodo consultado, no a un único día.

Implementación y pruebas añadidas en código; el propietario reportó **127 pruebas — OK** en Debian el 29-11-2026. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


### Incremento actual — completar tareas en lenguaje natural (2026-11-29)

- Acción nueva: `complete_task`, con título literal copiado del mensaje original.
- Atlas consulta únicamente tareas abiertas y exige una coincidencia exacta y única. No usa coincidencia parcial ni fuzzy matching.
- Si no encuentra tarea o hay títulos duplicados, no escribe; deriva a `/tasks` y `/task done <id>`.
- Con coincidencia única, muestra título e ID y espera confirmación «sí»/«no».
- Al confirmar, llama al manager; este vuelve a validar tipo y estado antes de marcar completada.
- Código y pruebas añadidas en PR #31; el propietario reportó 133 pruebas — OK en Debian el 29-11-2026. No se ejecutaron pruebas ni workflows desde GitHub.


## Incremento PR #31 — cancelar tareas en lenguaje natural (2026-11-29)

- Acción cerrada nueva: `cancel_task`. El modelo debe copiar en `title` un título literal presente en el mensaje original; no puede inventar IDs ni otros campos.
- Atlas consulta exclusivamente tareas abiertas y requiere una coincidencia exacta y única. No hay coincidencia parcial ni fuzzy matching. Sin coincidencia o con títulos duplicados, no se crea propuesta ni se modifica el almacenamiento.
- La vista previa muestra título e ID y exige confirmación explícita «sí»/«no». «No» descarta la propuesta.
- «Sí» llama a `OperationalMemoryManager.cancel_open_task(entry_id)`, que vuelve a comprobar que el registro sea de tipo `task` y permanezca en estado `open` antes de marcarlo `cancelled`.
- Cancelar eventos y borrar físicamente registros siguen fuera de la interpretación natural. La reprogramación natural de eventos se añadió en el incremento posterior documentado a continuación; los comandos explícitos existentes permanecen disponibles.
- Se añadieron pruebas de contrato, coincidencia única/exacta, rechazo, duplicados, ausencia de coincidencia y revalidación del estado al confirmar.
- **Validación local comunicada por el propietario (2026-11-29):** `test_operational_*.py` ejecutó 59 pruebas — OK; `test_local_console_composition.py` ejecutó 14 pruebas — OK. Ambos grupos pasaron en Debian y cubren la cancelación natural de tareas y su composición local. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. Las 133 pruebas OK anteriores corresponden al incremento de finalización natural.


## Incremento PR #31 — reprogramación natural de eventos (2026-11-29)

Se incorpora la acción cerrada `reschedule_event` al contrato de intención natural, sin ampliar el número ni la forma de los campos JSON. El modelo debe copiar literalmente el título del evento y exactamente una nueva fecha: `starts_at` ISO-8601 con offset explícito o `time_expression` relativa literal. Atlas resuelve la fecha relativa mediante `RelativeDateTimeResolver` y `ATLAS_TIMEZONE`; el modelo no calcula fechas ni genera identificadores.

Atlas consulta únicamente eventos abiertos, exige una coincidencia exacta y única por título y rechaza ausencia, duplicados o un conjunto demasiado grande. El preview muestra el inicio actual, el nuevo inicio y el ID. La propuesta queda pendiente de «sí»/«no»; solo «sí» llama al caso de uso existente `OperationalMemoryManager.reschedule_event`, que vuelve a comprobar tipo y estado abierto. «No» descarta sin escribir. Los comandos explícitos `/event move <id> <inicio-ISO-8601-con-offset>` se conservan.

No se habilita cancelar eventos naturalmente, borrar registros, cambiar título/ubicación/duración, ni reprogramación ambigua o por coincidencia parcial. No se añade migración ni dependencia.

**Estado:** implementación y pruebas focalizadas añadidas en la rama del PR #31; pendiente de ejecución y validación local por el propietario en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

## Modelo local predeterminado — 2026-11-29

- El modelo predeterminado de Atlas es `gemma4:e2b-it-q4_K_M`; `ATLAS_MODEL` puede sobrescribirlo por sesión o entorno.
- El intérprete de intenciones operativas usa `num_predict=768` (antes 192). La prueba manual con Ollama confirmó que 192 podía terminar con `message.content` vacío y `done_reason=length`, mientras que 768 permitió completar una respuesta JSON.
- Esa prueba manual usó un prompt reducido y produjo una estructura incompleta (`action=schedule` y solo tres claves), por lo que **no valida el contrato cerrado de Atlas**. La validación local de la integración real sigue pendiente.
- No se han ejecutado pruebas, compilaciones ni workflows desde GitHub.



## Incremento reciente — consultas semanales con continuidad y respuesta natural (2026-11-29)

### Problemas observados en Debian

El propietario comunicó estos comportamientos:
- «¿Qué eventos tengo la próxima semana?» produjo «No pude validar la intención devuelta por el modelo», sin cambios.
- «¿Y para la próxima semana?» perdió el referente de la consulta previa y el chat general pidió aclaración sobre planes/tareas.
- Las consultas que sí se ejecutaban exponían una plantilla técnica con timestamps UTC e IDs en lugar de una respuesta conversacional local.

La inspección confirmó dos causas en el flujo:
1. La clasificación semanal dependía del JSON completo del LLM, aunque el periodo ya pertenecía a una gramática local cerrada y determinista.
2. `ConsoleOperationalAssistant` intercepta las consultas antes de la conversación normal. Este incremento incorpora sus turnos al mismo historial persistido que consume Ollama, permitiendo continuidad también en consultas operativas.

### Implementación en PR #31

- `ConsoleOperationalAssistant` reconoce de forma determinista consultas semanales explícitas de eventos/citas y tareas/pendientes. Solo acepta expresiones semanales ya admitidas por `RelativeDateTimeResolver`; copia la expresión literal del mensaje y conserva los límites ISO lunes 00:00 a lunes siguiente 00:00, con `ATLAS_TIMEZONE`.
- Se conserva el tipo de la última consulta de agenda en la instancia viva como fast-path. Además, los turnos operativos se persisten en el historial de la conversación; un seguimiento semanal breve puede recuperar el tipo de consulta anterior desde ese historial incluso después de reiniciar Atlas. El historial solo aporta continuidad y nunca autoriza mutaciones.
- Se añade `OllamaOperationalResponseFormatter`. Atlas recupera primero eventos o tareas mediante el manager; luego entrega al formateador una proyección acotada de hechos verificados, con fechas/horas convertidas a la zona configurada cuando corresponda, separada del historial conversacional. El formateador solo redacta texto: no recibe repositorios, managers, SQL ni herramientas.
- Las respuestas de eventos evitan IDs y timestamps UTC. Si el modelo de redacción falla o devuelve contenido vacío/inválido, se usa un fallback determinista natural basado en los mismos datos. Si no hay `ATLAS_TIMEZONE`, el fallback identifica la hora como UTC en lugar de asumir una zona local.
- Las consultas siguen siendo read-only. No se modifica el contrato de escritura, la confirmación explícita ni la autoridad del manager.

### Validación

Se añadieron pruebas para el reconocimiento semanal independiente del modelo, seguimiento contextual, presentación de hora local sin IDs y el adaptador de redacción Ollama. **Pendiente de ejecución local en Debian por el propietario.** No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. La validación anterior de 127 pruebas corresponde al incremento semanal anterior y no cubre estos cambios.

### Siguiente paso

Actualizar la rama en Debian y ejecutar las pruebas focalizadas de `test_operational_assistant.py`, `test_ollama_operational_response.py` y `test_local_console_composition.py`; compartir el resultado antes de ampliar el alcance.

## Actualización — continuidad conversacional y personalidad de Atlas (2026-11-29)

Principio acordado: **Atlas controla la verdad; Gemma controla la forma de expresarla.** No se deben construir árboles de frases para preguntas repetidas ni reglas que asignen una broma a cada número de repetición. La personalidad y la elección de palabras pertenecen al modelo; Atlas conserva la autoridad sobre los hechos, permisos y mutaciones.

Implementación añadida en PR #31:
- `ConsoleOperationalAssistant` obtiene el historial reciente (hasta 16 mensajes) de la conversación activa antes de responder a una consulta operativa y persiste el turno de usuario/respuesta en el mismo `SQLiteConversationRepository`.
- `OllamaOperationalResponseFormatter` recibe el historial como mensajes conversacionales y, por separado, los hechos actuales de eventos o tareas recuperados por Atlas.
- El prompt establece que el historial sirve para continuidad y referencias, pero no es fuente de verdad. Para fechas, horas, ubicaciones y registros actuales prevalecen los hechos verificados que Atlas acaba de recuperar.
- El prompt permite ingenio y humor ligero cuando encajan, sin obligar a bromear ni utilizar respuestas prefabricadas. El prompt general de `OllamaResponseGenerator` adopta el mismo principio.
- La temperatura general y la del formateador operativo se ajustaron a 0.65 para permitir una expresión menos rígida. Esta configuración afecta la redacción, no la autoridad ni la validación de operaciones.
- Las consultas de eventos y tareas siguen siendo de solo lectura. El modelo no obtiene acceso a managers, repositorios, SQL ni herramientas. Preview, confirmación y validación de escrituras permanecen bajo control de Atlas.
- Si Ollama no está disponible o produce una salida inválida, el adaptador devuelve control al fallback determinista basado en los hechos verificados.

Se añadieron pruebas de historial conversacional, presentación de hechos de tareas y repetición de consultas semanales. **Pendientes de ejecución local por el propietario en Debian.** No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

### Ajuste de perspectiva en respuestas operativas — 2026-11-29

La prueba manual con Gemma mostró respuestas naturales y variadas, pero algunas describían la ausencia de tareas en primera persona («no tengo ninguna tarea»), como si la agenda perteneciera a Atlas. Se ajusta el prompt de `OllamaOperationalResponseFormatter` para fijar el referente: eventos, citas y tareas pertenecen al usuario. Gemma debe hablarle en segunda persona («tienes», «tus tareas») o usar una formulación impersonal clara, y no atribuirse compromisos propios. El ajuste no introduce frases prefabricadas ni reglas de repetición; conserva libertad de redacción, humor ligero y reconocimiento contextual. Atlas sigue siendo la fuente de verdad y el modelo solo recibe hechos actuales verificados.

Para evitar presentar respuestas incompletas, el formateador aumenta `max_tokens` de 256 a 384 y comprueba `LLMResponse.finish_reason`: si Ollama informa `length` (límite `num_predict`), devuelve `None` y deja que Atlas utilice el fallback determinista. Los motivos normales como `stop` conservan la respuesta generada. Se añadieron regresiones para el límite configurado, el rechazo de `length` y la aceptación de `stop`.

**Validación local comunicada por el propietario (2026-11-29):** `test_ollama_operational_response.py` ejecutó 7 pruebas — `OK` en Debian. Esto valida el contrato del formateador, la perspectiva y el manejo de respuestas truncadas en pruebas unitarias; no demuestra todavía el comportamiento de generación real de Gemma con el nuevo límite. La prueba manual de respuestas reales con Ollama queda pendiente. No se ejecutaron pruebas ni workflows desde GitHub.


### Aislamiento de categoría en redacción operacional — 2026-11-29

La prueba conversacional manual mostró que Gemma podía mezclar «eventos» y «tareas» en una respuesta aunque Atlas hubiera consultado una sola categoría. `OllamaOperationalResponseFormatter` ahora incluye en la consulta actual una categoría exclusiva («eventos y citas» o «tareas y pendientes»); el prompt establece que el historial solo sirve para continuidad y nunca puede cambiar esa categoría. Como defensa adicional, se rechaza una respuesta generada que mencione términos de la categoría contraria y se devuelve `None` para activar el fallback determinista del asistente. Así, el texto final no puede ampliar la consulta ni atribuir a Atlas una búsqueda que no realizó.

Se añadieron cinco regresiones: ambas direcciones de contaminación cruzada y ambas categorías con historial de la categoría opuesta. **Pendiente de validación local por el propietario en Debian.** No se ejecutaron pruebas ni workflows desde GitHub.


## Evidencia local — respuestas operativas (2026-11-30)

El propietario comunicó que `python -m unittest discover -s tests -p 'test_ollama_operational_response.py' -v` terminó con `Ran 12 tests ... OK` en Debian.

La prueba manual con `gemma4:e2b-it-q4_K_M` confirmó el aislamiento de categoría y la continuidad del día entre seguimientos: eventos → tareas → miércoles → eventos. Cada respuesta se mantuvo dentro de la categoría solicitada y el día seleccionado se conservó.

También se observó que la consulta combinada «¿Qué eventos y tareas tengo para el próximo jueves?» fue rechazada por la validación de intención; no hubo modificación de datos. Esto confirma que la consulta combinada y la expresión «próximo [día de semana]» todavía no están implementadas. El rechazo es el comportamiento seguro actual, no una validación positiva de esa capacidad.

No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

## Implementación inicial — Intent Planner y recuperación multi-fuente (2026-11-30)

**Contrato:** [atlas-retrieval-plan/1](design/intent-planning-and-retrieval-contract.md)  
**JSON Schema:** [atlas-retrieval-plan-v1.schema.json](../schemas/atlas-retrieval-plan-v1.schema.json)

Se implementaron los cinco pasos iniciales en esta rama:

1. Contrato JSON formal y parser estricto `RetrievalPlan`.
2. `OllamaRetrievalPlanner` para solicitar planes a Gemma y `IntentPlanValidator` para validar estructura, argumentos, procedencia temporal, permisos y presupuesto.
3. `CapabilityRegistry`, `RetrievalPolicy` y `RetrievalCoordinator`; el coordinador valida y autoriza todas las capacidades antes de ejecutar alguna.
4. Capacidades read-only `events.search` y `tasks.search`, adaptadas a `OperationalMemoryManager`.
5. Composición en CLI y en `ConsoleOperationalAssistant`; consultas de agenda pasan por el planificador, soportan una o ambas fuentes y comparten una única resolución de fecha por plan. Gemma redacta los resultados normalizados; hay fallback determinista si la generación falla o los resultados se truncan.

Las escrituras permanecen fuera del protocolo y siguen utilizando el flujo anterior de preview y confirmación. No se añadieron capacidades de mutación.

### Límites pendientes

- El catálogo solo contiene eventos y tareas; memoria personal, conversaciones y documentos aún no están conectados.
- El planificador se activa en la ruta operacional, no como router universal de todas las conversaciones.
- La política actual es una allowlist local `operational.read`; falta autorización dinámica por actor/proyecto antes de ampliar fuentes.
- No hay timeout/cancelación por executor ni auditoría específica de planes todavía.
- La ruta heredada de escritura sigue siendo transitoria y conserva parte de la clasificación por indicadores de texto.
- El JSON Schema deja los argumentos específicos a los subcontratos de cada capability; los validadores del registro son obligatorios.

### Validación

Se añadieron 23 pruebas en `tests/unit/test_retrieval_planning.py` y 2 pruebas para redacción multi-fuente en `tests/unit/test_ollama_operational_response.py`. El propietario reportó posteriormente la suite completa en Debian: `Ran 1753 tests in 34.501s — OK (skipped=1)`. El SHA local exacto de la ejecución no fue incluido. Esta evidencia cubre las pruebas automatizadas, pero no sustituye la prueba conversacional manual con Gemma.

### Próximo paso

Prueba manual local con Gemma para consulta combinada, aclaraciones, seguimientos contextuales y separación de escrituras. No ampliar el catálogo ni retirar el intérprete heredado antes de validar ese comportamiento. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Regresión de consola y modelo predeterminado — 2026-11-30

La consola mantiene el contrato uniforme `Atlas>` documentado en `docs/status-current.md`; las pruebas históricas que esperaban `Atlas:` se alinearon con ese contrato. Las aserciones de bienvenida y cierre del test de streaming también se actualizaron. `OllamaResponseGenerator` y la CLI comparten `DEFAULT_MODEL = "gemma4:e2b-it-q4_K_M"`, con prueba de regresión para el valor por defecto. El propietario reportó inicialmente 1,752 pruebas con ocho fallos antes de estos ajustes. Después de actualizar y aplicar las correcciones, reportó la suite completa: `Ran 1753 tests in 34.501s — OK (skipped=1)` en Debian. El SHA local exacto no fue incluido. No se ejecutaron pruebas en GitHub.


## Checkpoint de validación integral — 2026-11-30

El propietario confirmó que la suite completa de PR #31 finalizó en Debian con `Ran 1753 tests in 34.501s — OK (skipped=1)`. Esto sustituye el estado anterior de validación pendiente para el conjunto automatizado, incluidas las pruebas de Intent Planner y redacción multi-fuente. No se dispone del SHA local exacto del checkout usado, así que no atribuir el resultado a un commit concreto.

La prueba conversacional manual con Ollama/Gemma para el Intent Planner sigue pendiente. El catálogo permanece limitado a `events.search` y `tasks.search`; no añadir memoria personal, conversaciones ni documentos hasta comprobar consulta combinada, aclaraciones, continuidad, comportamiento ante fallos y derivación segura de escrituras. También siguen pendientes timeout/cancelación por executor, auditoría específica de planes y autorización dinámica por actor/proyecto.

No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. PR #31 continúa abierto y en Draft; no integrar sin autorización explícita del propietario.


## Diagnóstico seguro de recuperación — 2026-11-30

La primera prueba conversacional real del Intent Planner falló al consultar eventos y tareas para «la próxima semana». Atlas devolvió el fallback seguro y no realizó modificaciones. El fallo ocurre dentro de planificación o coordinación; el mensaje anterior no distinguía las etapas y ocultaba la excepción.

Se añadió logging mínimo en `ConsoleOperationalAssistant`: etapa (`planner`/`coordinator`), tipo de excepción y tipo de causa, sin contenido del usuario, historial, prompts, planes ni resultados. Se añadió una prueba de que el log no contiene la expresión del usuario. **Pendiente de validación local**. El siguiente paso es reproducir la consulta tras actualizar la rama y compartir únicamente la línea de diagnóstico. No relajar el contrato ni ampliar permisos antes de identificar la causa.

## Diagnóstico y corrección del truncamiento de Intent Planner — 2026-11-30

El propietario repitió la consulta combinada «¿Qué eventos y tareas tengo para la próxima semana?» y el runtime registró `retrieval planner rejected response reason=response_truncated`. Esto confirma que Ollama terminó la generación por límite (`finish_reason="length"`); el parser estricto no recibió un plan completo. No se ejecutó el coordinador ni hubo modificaciones.

La inspección de `src/atlas/cli.py` mostró que el proveedor estructurado para `OllamaOperationalIntentInterpreter` y `OllamaRetrievalPlanner` se configuraba con `response_format="json"`, pero omitía `think`. Ollama usa el valor predeterminado del modelo cuando el campo se omite; en modelos con razonamiento, esos tokens consumen el mismo presupuesto `num_predict` y pueden dejar incompleto el JSON. La API de Ollama documenta el parámetro `think` para controlar ese comportamiento.

**Corrección publicada:** el proveedor estructurado se construye con `think=False` y `response_format="json"`. La configuración del proveedor conversacional (`selected_provider`) y del formateador natural permanece sin cambios. Se conserva `max_tokens=512`, la comprobación de `finish_reason="length"` y el parser estricto. Se añadió una prueba de composición que verifica que solo el proveedor estructurado recibe `think=False`.

**Estado:** implementación y prueba publicadas en PR #31; validación local pendiente. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. PR #31 continúa abierto y en Draft. No ampliar capacidades ni aceptar respuestas truncadas.

**Siguiente paso:** actualizar Debian y ejecutar las pruebas focalizadas `test_ollama_streaming.py` y `test_retrieval_planning.py`; después repetir la consulta real. Si persiste el truncamiento, inspeccionar la configuración efectiva y metadatos de generación sin registrar prompts ni contenido personal.

## Diagnóstico de forma de solicitudes del Intent Planner — 2026-11-30

Después de configurar `think=False`, la reproducción local dejó de fallar por truncamiento y el parser informó `invalid_request_shape`. El código anterior agrupaba tres causas distintas en un mismo diagnóstico: un elemento de `requests` que no era objeto, ausencia de `capability` o `arguments`, o presencia de campos adicionales.

**Cambio publicado:** `RetrievalPlan.from_json` ahora distingue esos tres rechazos con mensajes internos diferentes y el planificador los transforma en códigos no sensibles: `request_not_object`, `request_fields_missing` y `request_fields_unknown`. No se registra la salida de Gemma, las claves arbitrarias, los argumentos ni el mensaje del usuario. Se añadieron pruebas para los tres rechazos y para el logging seguro del caso de campos ausentes.

**Estado:** cambios pendientes de validación local en Debian. No se relajó el contrato `atlas-retrieval-plan/1`; ningún plan malformado puede alcanzar el coordinador.

**Siguiente paso:** ejecutar `test_retrieval_planning.py` y repetir la consulta combinada para identificar el subcaso exacto. No añadir normalización automática ni aceptar campos desconocidos.


## Diagnóstico de campos adicionales del Intent Planner — 2026-11-30

El propietario ejecutó las pruebas focalizadas de recuperación en Debian: `Ran 30 tests — OK`. La consulta manual combinada «¿Qué eventos y tareas tengo para la próxima semana?» produjo `request_fields_unknown`. Por tanto, Gemma entregó JSON que llegó al parser, pero al menos un elemento de `requests` contiene campos distintos de los dos permitidos: `capability` y `arguments`. La validación lo rechazó antes del coordinador; no se ejecutaron capacidades ni hubo modificaciones.

**Cambio publicado:** `RetrievalPlan.from_json` emite un error tipado que conserva solo los nombres de campos desconocidos. `OllamaRetrievalPlanner` registra hasta ocho nombres con formato ASCII y longitud acotados; los valores, el JSON completo, el prompt, el historial y el mensaje del usuario nunca se registran. Se añadió una prueba para verificar el diagnóstico de `query` sin filtrar su valor ni el contenido de la consulta. El contrato permanece estricto: no se aceptan ni descartan silenciosamente claves adicionales.

**Estado:** 30 pruebas OK comunicadas por el propietario para la versión anterior a este cambio. La nueva regresión y el código de diagnóstico están pendientes de validación local en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. PR #31 sigue abierto como Draft; no se integró.

**Siguiente paso:** ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v` tras actualizar la rama y repetir la consulta. Compartir solo `fields=...` de la línea de rechazo. No ampliar el esquema hasta identificar la clave y demostrar que es un dato legítimo del contrato.


## Corrección del anidamiento de `limit` en Intent Planner — 2026-11-30

La reproducción local tras el diagnóstico de campos desconocidos identificó `request_fields_unknown fields=limit`. Gemma emitía `limit` en el objeto exterior de una solicitud, en lugar de anidarlo en `arguments`. El contrato `atlas-retrieval-plan/1` exige exactamente las claves `capability` y `arguments` en ese nivel. El límite está permitido dentro de `arguments`, donde `operational_retrieval.py` lo valida como entero entre 1 y 20. El rechazo ocurrió antes del coordinador y no se ejecutaron capacidades ni hubo modificaciones.

**Cambio publicado:** el prompt de `OllamaRetrievalPlanner` ahora recalca que `limit` pertenece siempre dentro de `arguments`, prohíbe explícitamente colocarlo junto a `capability` y `arguments`, y ofrece un ejemplo de consulta combinada de eventos y tareas. Se conserva el esquema cerrado, la validación de rango y el rechazo de campos extra. La prueba de logging seguro ahora usa el caso real `limit`; se añadió una regresión que comprueba el texto de las instrucciones.

**Estado:** el propietario reportó 31 pruebas OK antes de este cambio. La nueva implementación y las pruebas añadidas están pendientes de validación local en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. PR #31 sigue abierto como Draft.

**Siguiente paso:** actualizar la rama y ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v`; después repetir la consulta combinada con Gemma. No aceptar campos adicionales ni corregirlos automáticamente en el parser.


## Diagnóstico de campos raíz del Intent Planner — 2026-11-30

La consulta combinada posterior al ajuste de `limit` produjo `invalid_top_level_fields`. El rechazo sucede en la validación del objeto raíz de `atlas-retrieval-plan/1`, antes de procesar capacidades o ejecutar operaciones. El contrato requiere exactamente cuatro claves: `protocol`, `outcome`, `requests` y `clarification`.

Se publicó un diagnóstico acotado:
- El parser distingue un JSON raíz que no es objeto de un objeto con campos raíz ausentes o desconocidos.
- Un error tipado conserva únicamente los nombres de claves ausentes y desconocidas.
- El planificador registra como máximo ocho nombres por categoría, solo si cumplen un formato ASCII limitado y una longitud de hasta 64 caracteres.
- No se registran valores, contenido JSON, mensajes, prompts ni historial.
- Se añadieron pruebas para claves desconocidas, claves ausentes, raíz no objeto y protección de datos en los logs.

**Validación:** pendiente de ejecución local en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. El contrato y las capacidades autorizadas no se modificaron.

**Siguiente paso:** ejecutar las pruebas focalizadas de recuperación y repetir la consulta. La siguiente línea de rechazo debe mostrar `missing=...` y `unknown=...`, lo que permitirá corregir la instrucción concreta del modelo sin aceptar estructuras adicionales.


## Corrección de campo raíz obligatorio `clarification` — 2026-11-30

La prueba conversacional local de «¿Qué eventos y tareas tengo para la próxima semana?» produjo `invalid_top_level_fields missing=clarification unknown=none`. Esto confirma que el JSON raíz no contiene la clave obligatoria `clarification`; no hay claves desconocidas. El parser rechazó el plan antes de la validación/ejecución de capacidades, por lo que no se ejecutaron búsquedas ni hubo modificaciones.

**Cambio preparado:** reforzar el prompt de `OllamaRetrievalPlanner` para declarar explícitamente que la raíz debe incluir exactamente `protocol`, `outcome`, `requests` y `clarification`, y que `clarification` debe escribirse siempre como `null` JSON cuando no haya aclaración pendiente. Se amplía la prueba del prompt para fijar esta instrucción. El parser continúa estricto y no completa campos omitidos automáticamente.

**Validación:** el propietario reportó `Ran 35 tests ... OK` en Debian antes de este ajuste. Las pruebas que cubren la nueva instrucción están pendientes de ejecución local. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. PR #31 permanece abierto como Draft.

**Siguiente paso:** actualizar la rama, ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v` y repetir la consulta combinada con Gemma. Si el rechazo persiste, compartir la nueva línea `missing=... unknown=...`; no relajar el contrato ni auto-reparar el JSON.


## Diagnóstico de outcome no canónico en Intent Planner — 2026-11-30

El propietario repitió en Debian la consulta «¿Qué tareas tengo para esta semana?» dos veces. En ambas, Gemma produjo un plan rechazado con `reason=invalid_outcome`; no se ejecutó ninguna búsqueda ni se realizó modificación. El seguimiento «¿Y eventos?» sí funcionó mediante la resolución determinista de categoría y recuperó la cita del dentista del jueves 3 de diciembre de 2026 a las 10:00 a. m. Esto confirma que la continuidad de categoría funciona, mientras el plan generado para consultas de tareas todavía no satisface el campo `outcome` del contrato.

**Cambio diagnóstico publicado:** `OllamaRetrievalPlanner` registra ahora el valor de `outcome` únicamente cuando es un token ASCII breve y acotado. Si el valor contiene texto libre o caracteres no admitidos, registra `<noncanonical>`. Nunca registra el plan, el mensaje del usuario, el historial ni valores de campos arbitrarios. Se añadieron dos pruebas para verificar el diagnóstico seguro y evitar exposición de texto libre.

**Contrato sin cambios:** los únicos valores admitidos siguen siendo `retrieve`, `clarify` y `no_retrieval`. No se normalizan, traducen ni corrigen valores generados por Gemma; cualquier otro valor continúa rechazándose antes de ejecutar capacidades.

**Validación:** los cambios están publicados, pero pendientes de ejecución local por el propietario. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** actualizar la rama, ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v` y repetir una sola vez «¿Qué tareas tengo para esta semana?». Compartir la nueva línea `retrieval planner rejected plan reason=invalid_outcome outcome=...`. Ese token permitirá decidir si basta con corregir la instrucción del prompt o si el modelo está emitiendo una intención semántica incorrecta.


## Validación local de consultas de tareas tras diagnóstico de outcome — 2026-11-30

El propietario actualizó la rama y reportó `Ran 38 tests ... OK` para `test_retrieval_planning.py`. Después inició Atlas con `ATLAS_TIMEZONE=America/Santo_Domingo` y consultó «¿Qué tareas tengo para esta semana?». La consulta se completó correctamente: Atlas informó la tarea «pagar la factura», con vencimiento el martes 1 de diciembre de 2026 a las 11:59 p. m.

En esta ejecución no apareció el rechazo `invalid_outcome`; por tanto, la ruta de recuperación de tareas produjo y ejecutó un plan aceptado. El vencimiento coincide con la tarea creada y confirmada anteriormente. El cambio diagnóstico permanece como protección para identificar de forma segura cualquier futura emisión no canónica.

**Alcance de la validación:** se confirma una consulta conversacional satisfactoria y 38 pruebas focalizadas aprobadas. No se considera todavía demostrada la estabilidad ante todas las variaciones de consulta ni se declara ejecutada la suite completa. No se ejecutaron pruebas desde GitHub.

**Siguiente paso recomendado:** verificar continuidad entre consultas de categoría y periodo con «¿Qué eventos tengo para esta semana?» y después «¿Y tareas?», comprobando que ambas mantengan el mismo intervalo temporal.


## Validación local de continuidad entre categorías — 2026-11-30

El propietario reportó en Debian que la suite focalizada de recuperación terminó con:

```
Ran 38 tests in 0.006s

OK
```

A continuación ejecutó Atlas con `ATLAS_TIMEZONE=America/Santo_Domingo` y realizó esta secuencia conversacional:

1. «¿Qué tareas tengo para esta semana?» → Atlas recuperó «pagar la factura», con vencimiento el martes 1 de diciembre de 2026 a las 11:59 p. m.
2. «¿Qué eventos tengo para esta semana?» → Atlas recuperó la cita en el dentista del jueves 3 de diciembre de 2026 a las 10:00 a. m.
3. «¿Y tareas?» → Atlas volvió a recuperar «pagar la factura», manteniendo el periodo de esta semana.

No se observó `invalid_outcome` ni una contaminación entre categorías. La evidencia confirma esta secuencia concreta de consultas y el seguimiento que cambia únicamente el tipo de registro, conservando el intervalo semanal.

**Alcance:** 38 pruebas focalizadas y una secuencia manual satisfactoria comunicadas por el propietario. No equivale a validar todas las variantes de continuidad, consultas combinadas o periodos relativos. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** probar el seguimiento de periodo «¿Y la semana siguiente?» después de una consulta semanal explícita, verificando que Atlas cambie el intervalo al lunes siguiente y conserve el tipo de registro cuando la pregunta no lo cambie. Después se comprobará el cambio combinado de periodo y categoría. No ampliar el catálogo de capacidades todavía.


## Corrección de continuidad tras cambiar el periodo semanal — 2026-11-30

La prueba conversacional manual confirmó una regresión encadenada:

1. «¿Qué eventos tengo para esta semana?» recuperó la cita del dentista.
2. «¿Y la semana siguiente?» respondió correctamente que no había eventos ni tareas.
3. «¿Y tareas?» perdió el periodo recién consultado y recuperó «pagar la factura», que pertenece a esta semana.

La inspección de `ConsoleOperationalAssistant` identificó la causa: al completar una recuperación mediante Intent Planner, el adaptador limpiaba el contexto temporal anterior, pero no guardaba el alcance semanal del plan validado. Por eso el seguimiento posterior de categoría ya no podía heredar «la semana siguiente».

**Corrección publicada en la rama:** después de una ejecución read-only satisfactoria, Atlas conserva el alcance semanal solo si todas las solicitudes del plan usan la misma expresión semanal relativa y capacidades registradas `events.search` / `tasks.search`. Se guarda el periodo validado, no texto temporal arbitrario ni valores generados fuera del contrato. Si el plan no cumple esas condiciones, no se conserva un nuevo alcance semanal. Las escrituras siguen fuera de este flujo.

**Regresión añadida:** `test_kind_follow_up_keeps_week_changed_by_retrieval_planner` modela la secuencia «eventos esta semana» → «semana siguiente» → «tareas» y verifica que la última lectura use el intervalo del 7 al 14 de diciembre de 2026, no el de la semana anterior.

**Validación pendiente:** el código y la prueba están publicados, pero el propietario aún debe ejecutar la suite focalizada en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. No declarar corregido el comportamiento hasta recibir el resultado local.

**Siguiente paso:** actualizar Debian y ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v`; después repetir la secuencia conversacional y comprobar que «¿Y tareas?» mantenga el periodo de la semana siguiente.


## Validación local de continuidad entre periodo y categoría — 2026-11-30

El propietario ejecutó en Debian la suite focalizada de recuperación y reportó:

```
Ran 39 tests in 0.007s

OK
```

Después inició Atlas con `ATLAS_TIMEZONE=America/Santo_Domingo` y probó esta secuencia real con Gemma:

1. «¿Qué eventos tengo para esta semana?» → Atlas recuperó la cita en el dentista del jueves 3 de diciembre de 2026 a las 10:00 a. m.
2. «¿Y la semana siguiente?» → Atlas indicó que no había eventos ni tareas registradas para ese periodo.
3. «¿Y tareas?» → Atlas indicó que no había tareas programadas para la próxima semana.

La tercera respuesta conserva el periodo introducido en la segunda consulta y cambia únicamente la categoría consultada. En particular, no recupera «pagar la factura», cuyo vencimiento corresponde al 1 de diciembre y queda fuera de la semana siguiente. Esto confirma la corrección de continuidad temporal en la interacción real con Gemma, además de la regresión unitaria.

**Alcance:** 39 pruebas focalizadas y esta secuencia conversacional concreta fueron reportadas como satisfactorias por el propietario. No equivale a validar todas las formulaciones posibles ni la suite completa. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** continuar la validación conversacional con variaciones de seguimiento y consultas combinadas, manteniendo el catálogo read-only limitado a `events.search` y `tasks.search`. No ampliar capacidades hasta completar esa evaluación.


## Diseño del puerto neutral LLM — 2026-12-03

Se publicó la propuesta [`atlas-llm-provider/1`](contracts/llm-provider-port-atlas-llm-provider-1.md), complementaria a [`atlas-model-interaction/1`](contracts/model-interaction-atlas-model-interaction-1.md).

El puerto propuesto recibe una solicitud semántica completa y configuración técnica confiable, y devuelve una decisión `final`, `clarification` o `invoke` normalizada. El adaptador es responsable de traducir el protocolo del proveedor, comprobar completitud/formato y normalizar errores; el runtime vuelve a validar la semántica contra las capacidades expuestas y el estado del turno. El adaptador nunca ejecuta capacidades ni conoce autoridad, permisos o políticas.

El contrato define modos estructurados `native_tool_calls` y `structured_output`, prohíbe fallback de texto libre, normaliza errores de proveedor, separa metadatos técnicos de evidencia de dominio, rechaza truncamiento y ambigüedad y excluye streaming semántico parcial en v1. La compatibilidad se registra por combinación exacta de proveedor/adaptador/modelo y requiere evidencia local.

El puerto textual `LLMRequest`/`LLMResponse` sigue siendo heredado y podrá coexistir durante la transición para consumidores conversacionales sin autoridad de herramientas. No se modificó código ni se ejecutaron pruebas. No se ha demostrado que Gemma 4 E2B/Ollama soporte el mecanismo estructurado requerido.

**Estado:** propuesta documental publicada, pendiente de revisión/aprobación. **Siguiente paso:** revisión del contrato y evaluación local del protocolo real de Ollama/Gemma antes de diseñar o implementar el adaptador estructurado.
