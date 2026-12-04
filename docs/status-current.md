## Decisión vigente — contrato semántico del Model Runtime (2026-12-03)

El propietario aprobó la dirección arquitectónica en la que el modelo local es el cerebro de Atlas y autorizó avanzar con el diseño del contrato. Se definió la propuesta semántica versionada `atlas-model-interaction/1` en [docs/contracts/model-interaction-atlas-model-interaction-1.md](contracts/model-interaction-atlas-model-interaction-1.md).

El contrato separa `ModelTurnRequest`, `ModelDecision`, `CapabilityCall`, `CapabilityResult`, `ModelMessage` y `CapabilityDescriptor`. El modelo puede decidir exactamente una de tres modalidades: `final`, `clarification` o `invoke`. Las llamadas identifican capacidad, versión, argumentos y un `call_id` de correlación; Atlas genera un `invocation_id` interno. Los resultados distinguen `success`, `rejected`, `approval_required`, `error`, `partial` y `uncertain`.

Quedaron definidas además las reglas para lotes independientes y ordenados, referencias canónicas opacas de recursos, idempotencia controlada por Atlas, reconciliación de escrituras inciertas, aclaraciones, aprobación humana separada, límites del runtime, errores del proveedor y trazabilidad. Identidad, autoridad, permisos, políticas, catálogo y ejecución permanecen bajo control de Atlas. La semántica no selecciona todavía el protocolo de Ollama ni habilita tool calling.

**Estado:** contrato semántico documentado en GitHub; implementación pendiente. No se modificó código ni se ejecutaron pruebas, compilaciones o workflows desde GitHub.

**Siguiente paso:** diseñar el contrato neutral del puerto LLM y su frontera con adaptadores de proveedor. Después se evaluará el protocolo real de Ollama/Gemma sin contaminar el contrato semántico con detalles del proveedor.

Documentos relacionados:
- [Dirección arquitectónica del runtime](design/model-centric-assistant-runtime.md)
- [Mapa de transición](design/model-runtime-transition-map.md)
- [Contrato semántico `atlas-model-interaction/1`](contracts/model-interaction-atlas-model-interaction-1.md)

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


## Corrección de expectativas de consola y modelo predeterminado — 2026-11-30

El propietario reportó una ejecución completa de 1,752 pruebas en Debian con ocho fallos. La inspección de los archivos versionados confirmó que seis fallos procedían de expectativas antiguas en `test_assistant_console.py`: el contrato vigente de `console.py` y las regresiones de `test_console.py` establecen `Atlas>` para bienvenida, ayuda, respuestas y cierre, no `Atlas:`. Se alinearon las expectativas de salida/cierre e interrupción con ese contrato. En `test_ollama_streaming.py` se ajustaron las aserciones de bienvenida y salida al prefijo vigente.

El octavo fallo, sobre `DEFAULT_MODEL`, se resolvió en la implementación: `OllamaResponseGenerator` comparte ahora la constante `gemma4:e2b-it-q4_K_M` con la CLI y se añadió una regresión para el valor predeterminado. El checkout local reportado estaba en el commit `770f233`, anterior a esos cambios remotos; debe actualizarse con fast-forward antes de validar.

**Estado:** correcciones y pruebas actualizadas en PR #31; validación local posterior pendiente. El resultado de 1,752 pruebas comunicado corresponde al estado anterior a estas correcciones y no debe presentarse como suite aprobada. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

# Estado vigente de Atlas

## Continuidad de consultas de agenda por día de semana — 2026-11-30

Se amplía `ConsoleOperationalAssistant` para resolver seguimientos breves dentro de una semana consultada previamente:

- Después de consultar eventos o tareas de «esta semana» o «la próxima semana», expresiones como «¿Y el miércoles?» se resuelven como el día correspondiente dentro de esa semana, no como el próximo miércoles relativo al reloj actual.
- «¿Y las tareas?» o «¿Y los eventos?» conserva el día seleccionado y cambia únicamente el tipo de registro consultado.
- El contexto se recupera de los últimos mensajes de usuario persistidos cuando se crea una nueva instancia del asistente. El historial solo aporta el referente; Atlas vuelve a calcular el intervalo y consulta el manager.
- El intervalo diario usa medianoche local como inicio y la medianoche siguiente como límite exclusivo, con la zona entregada por `RelativeDateTimeResolver`.
- La interpretación es determinista y local. No se amplía el JSON de intención ni se otorga autoridad adicional a Ollama. Las consultas siguen siendo read-only.

Se añadieron regresiones para el seguimiento por día, el cambio de eventos a tareas y la recuperación del periodo desde el historial persistido.

**Estado:** implementación y pruebas añadidas en la rama de PR #31; **pendiente de validación local en Debian**. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

 > **HEAD de main observado al iniciar este incremento:** `7614457b4a0c7437249b2d0379aff68812c789dd`.
> **Corte documental:** 29 de noviembre de 2026.
> **Main actual:** PR #29 integrado mediante merge commit `c4e5655c37f4d7bd21d431d1c855b8f0cb2c0d0b` (21-11-2026). La suite comunicada fue ejecutada sobre el HEAD de PR `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`, antes de los commits documentales y del merge; no se ha reportado una nueva ejecución sobre el merge commit.
> **PR #29:** cerrado e integrado en `main`; HEAD probado `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`.
> **PR integrado:** [#29](https://github.com/yon30c/atlas/pull/29), merge commit `c4e5655c37f4d7bd21d431d1c855b8f0cb2c0d0b`.
> **Suite completa reportada:** sobre el HEAD de PR #29 `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`: **1,590 tests — OK (skipped=1)**, 34.753 s, Python 3.13.5. La validación precede al merge commit; no afirmar que se ejecutó sobre `main` después del merge.
> **Validación local de PR #29:** en Debian 13, HEAD `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`, árbol limpio y sincronizado con origin. Probe user-manager: `PASS` (descriptor, dos activaciones, ownership/mode privados y `RemoveOnStop=no`). Suite completa: `Ran 1590 tests in 34.753s`, `OK (skipped=1)`. Esta evidencia cubre ese HEAD y no demuestra system-manager, separación de privilegios ni despliegue. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.
> **Estado IPC:** handler/prototipo para conexiones ya aceptadas; solo `authority.ping` está implementado. No hay listener persistente, daemon administrativo ni acceso administrativo real a SQLite.
> **Estado de transporte:** ninguno aprobado para producción. Listener propio en filesystem privado: candidato para probe aislado; socket activation systemd sobre filesystem: suspendida por colisión destructiva observada; AF_UNIX abstracto: alternativa experimental con riesgos de preclaim/DoS y sin DAC.
> **Este documento diferencia** implementación publicada, cambios en PR, validación local reportada y capacidades conectadas al runtime.

## Presentación uniforme de respuestas de consola — 2026-11-29

Se centraliza en `src/atlas/adapters/console.py` el prefijo `Atlas>` para todas las respuestas del asistente, independientemente de si proceden del runtime conversacional, del asistente operacional o de los command handlers (memoria, agenda y otros comandos). El helper evita duplicar el prefijo cuando una respuesta ya lo contiene.

El streaming conserva su salida incremental y escribe el prefijo una sola vez. Los errores emitidos por el flujo streaming también mantienen el mismo prefijo. El mismo contrato se aplica a los mensajes generados por Atlas al iniciar, mostrar la ayuda, finalizar por comando/EOF o recibir una interrupción. El prompt del usuario (`Tú>`) conserva su formato propio.

Se añadió `tests/unit/test_console.py` para cubrir respuestas de command handler, runtime no streaming, streaming normal, errores streaming y prevención de prefijos duplicados. También se actualizaron las expectativas de `tests/unit/test_local_console_composition.py` para el nuevo prefijo de bienvenida y cierre.

**Validación local reportada por el propietario:** ambas ejecuciones indicadas finalizaron correctamente: `python -m unittest discover -s tests -p 'test_console.py' -v` y `python -m unittest discover -s tests -p 'test_local_console_composition.py' -v`. La validación cubre el contrato de presentación y la composición local correspondiente. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

## Prioridad de producto vigente — 2026-11-29


**Prioridad:** entregar primero un asistente personal local, básico y utilizable. No completar la arquitectura avanzada antes de tener valor funcional.

### Base y MVP implementado en PR #31
- Consola local, Ollama, streaming e historial conversacional SQLite.
- Memoria personal explícita y recuperación léxica acotada para el contexto de Ollama.
- Tareas/eventos con SQLite V2, repositorio, manager y comandos explícitos.
- Interpretación natural limitada para crear tareas/eventos, consultar por día/semana y completar tareas con coincidencia exacta y confirmación.
- La creación natural presenta una propuesta y requiere «sí» antes de escribir; «no» descarta.
- El intérprete devuelve JSON de esquema cerrado. Atlas valida y ejecuta casos de uso concretos.

- PR #31 permanece abierto como Draft; la finalización natural de tareas está implementada y validada localmente (133 pruebas OK).
### Fechas relativas de eventos — nuevo incremento
- ATLAS_TIMEZONE configura explícitamente la zona horaria IANA para interpretar expresiones relativas; ejemplo: America/Santo_Domingo.
- Expresiones iniciales: hoy, mañana, pasado mañana y días de la semana, combinados con una hora explícita como «a las nueve», «a las 15:30» o «a las 3 de la tarde».
- El modelo copia la frase temporal literal; Atlas la resuelve con RelativeDateTimeResolver, el reloj del sistema y zoneinfo. El modelo no calcula ni inventa el timestamp.
- La fecha/hora resuelta se muestra antes de pedir confirmación. Solo «sí» guarda el evento.
- Sin ATLAS_TIMEZONE, la operación falla de forma cerrada y pide configurar la zona.
- Horas locales inexistentes o ambiguas por DST se rechazan; el usuario puede usar ISO-8601 con offset explícito.
- Los vencimientos relativos de tareas y los filtros naturales por día/semana ISO ya están implementados; los filtros por hora y rangos arbitrarios siguen pendientes.

### Límites de la interpretación natural
- La finalización natural de tareas está implementada en el código de PR #31: exige título literal, coincidencia exacta y única entre tareas abiertas, muestra la tarea/ID y requiere confirmación. El propietario reportó 133 pruebas OK en Debian para este incremento.
- La cancelación natural de tareas está implementada y validada localmente: requiere título literal, coincidencia exacta y única y confirmación; el manager vuelve a validar que siga abierta. La reprogramación natural de eventos está implementada en el incremento actual y pendiente de validación local. Cancelar eventos y borrar registros siguen en comandos explícitos.
- No hay filtros por hora ni rangos arbitrarios; tampoco notificaciones, recurrencias, scheduler ni calendarios externos.
- El clasificador se ejecuta solo cuando el mensaje contiene indicios léxicos de agenda/tareas; el chat general sigue por el flujo conversacional normal.
- El modelo no accede a SQLite, SQL, archivos, shell ni herramientas genéricas.
- El backup cifrado de conversaciones no incluye todavía el archivo de memoria/agenda.

### Validación local comunicada
El propietario reportó 133 pruebas — OK en Debian para el incremento de finalización natural de tareas, incluyendo las pruebas focalizadas de contrato, asistente y composición CLI; las 127 pruebas anteriores validaron consultas naturales por día y semana. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** validar localmente la reprogramación natural de eventos recién implementada. La cancelación natural de tareas ya fue validada por el propietario (59 pruebas operativas y 14 de composición, ambas OK). La nueva capacidad no habilita modificaciones genéricas ni acceso directo del modelo al almacenamiento.

## Estado histórico de autoridad administrativa local e IPC — corte 2026-11-21

- PR #28 integró el alineamiento del contrato administrativo y `authority.ping` en `main`.
- PR #29 corrigió el probe opt-in para intercambiar `atlas-admin/1` y comprobar `completed/OK`; también registra las puertas de diseño del listener. Fue integrado en `main` mediante `c4e5655c37f4d7bd21d431d1c855b8f0cb2c0d0b`. El propietario validó localmente en Debian el HEAD de código del PR `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6` (detalles arriba).
- El handler recibe conexiones ya aceptadas; no crea ni gestiona un listener persistente. No existe daemon administrativo ni acceso administrativo real a SQLite.
- `authority.ping` es la única operación administrativa funcional. Las otras seis operaciones siguen bloqueadas/no implementadas.
- La observación destructiva de colisión de pathname en Debian systemd 257.13 mantiene suspendida la socket activation sobre filesystem. No repetir el escenario destructivo.
- Alternativas:
  - **A — Listener creado por proceso en filesystem privado:** próximo probe aislado recomendado; requiere demostrar colisiones no destructivas, exclusión de stale cleanup automático, concurrencia y cleanup condicionado por identidad.
  - **B — systemd socket activation filesystem:** suspendida; no usar como baseline ni desplegar.
  - **C — AF_UNIX abstracto:** probe separado; no tiene controles DAC de filesystem y requiere evaluar preclaim, exposición local y DoS.
- Los probes deben ser opt-in, temporales, con recursos únicos bajo directorios temporales privados, sin `sudo`, sin `/run` ni `/var/lib`, y sin tocar recursos o unidades Atlas existentes.
- Próximo paso: diseñar y ejecutar, por separado, los probes A y C; comparar evidencia antes de seleccionar transporte. Ninguno queda aprobado por el merge de PR #29.

**Límite de esta validación:** el probe user-manager no valida system-manager, separación de privilegios ni despliegue. No autoriza listener persistente, selección de transporte de producción, unidades systemd de producción, cambios del host, usuarios/grupos, permisos/privilegios, acceso SQLite, provisioning o ejecución de operaciones administrativas. Socket activation sobre filesystem permanece suspendida.


## Posicionamiento

Atlas es software funcional en desarrollo incremental. Dispone de una experiencia conversacional local con Ollama, persistencia SQLite de conversaciones, administración, exportación y backup cifrado. En paralelo, el repositorio contiene una base creciente de Identity, Authentication, CAM, Project/Environment, Workspace y delegación AGENT.

Atlas todavía no es la plataforma autónoma completa de la visión. La presencia de servicios, repositorios y pruebas no significa que las capacidades estén conectadas a la consola ni que exista un runtime protegido de extremo a extremo.

## Capacidades implementadas en la rama revisada

- Consola conversacional local mediante `python -m atlas`, integración con Ollama, streaming y modo offline informativo.
- Persistencia SQLite de conversaciones, recuperación de conversación activa, administración, exportación JSON y backup cifrado con verificación/restauración.
- Interpretación y planificación funcional F1 mediante contratos y servicios aislados; no está conectada al flujo de consola.
- Capacidades locales de Workspace para listar y leer archivos; protocolo controlado de escritura disponible como componente, pero no habilitado en el catálogo/runtime.
- Gate CAM local de solo lectura para `workspace.list` y `workspace.read`, con identidad canónica, Project/Environment, Grant y UoW compartida; no conectado a CLI/runtime.
- Persistencia canónica de Identity(USER), Project, Environment, Grants, asociaciones Project–Environment y Workspaces.
- Primitivas de autenticación nativa con Argon2id, autenticadores, proofs de un solo uso y persistencia separada de Authentication Authority e Identity Authority.
- Servicios de identidad verificada USER y AGENT, con validación de evidencia y revalidación dentro de la UoW cuando corresponde.
- Identidad AGENT, binding nativo, delegaciones explícitas emitidas/revocadas por el propietario y evidencia de delegación verificada de corta duración.
- Renovación delegada de Grants bajo CAM, con scope exacto y revalidación de identidad, delegación y asociación Project–Environment.
- Bootstrap administrativo local de Platform Admin y lifecycle de asociaciones Project–Environment con CAS, ledger de eventos y composición confiable.
- Separación de capacidades lifecycle 7B.6B: repositorio Workspace sin operaciones de transición de asociación y writer lifecycle interno ligado a la UoW del servicio.
- Composición compartida de almacenamiento SQLite de autoridad (PR #21): una instancia `SQLiteDatabase` y una `SQLiteLocalAuthorityUnitOfWorkFactory` ligada a ella; lifecycle puede reutilizar la misma factory. La composición no crea archivos, inicializa SQLite ni aplica migraciones.

## Evidencia local

El propietario reportó en Debian, sobre la rama `feat/local-authority-storage-composition` en el HEAD `c69b19f2ca815d1afc1e631e3de975b5f0654068`, antes de integrar PR #21:

```text
Ran 1547 tests in 35.761s

OK
```

También reportó que `python -m compileall -q src tests` terminó sin errores. El PR #21 se integró por squash en `main` como `5deb6bf1cf1a53a1eb905d5c23e61f4f027c5fee`; el contenido de código integrado coincide con el HEAD validado. No se reportó una ejecución de GitHub Actions.

La validación no equivale a pruebas E2E ni a una prueba de despliegue productivo. No debe ampliarse a garantías que la suite no cubre ni a la habilitación del runtime.

## Estado de dominios de la visión

| Dominio | Estado documental |
|---|---|
| Atlas Terminal y conversaciones | Funcional en el alcance conversacional descrito; no ejecuta herramientas |
| Assistant / AtlasCore | Composición conversacional funcional; planificación aislada, orquestación de capacidades pendiente |
| Authentication Authority | Primitivas nativas, Argon2id y persistencia implementadas; login desplegado y bootstrap de producción pendientes |
| Identity Authority | Identidad canónica USER/AGENT y bindings nativos implementados; integración completa de clientes pendiente |
| Verified identity | Servicios USER/AGENT y revalidación transaccional implementados; consumidores/runtime aún requieren integración y validación E2E |
| CAM / Grants | Evaluación, emisión, revocación y renovación implementadas parcialmente; no equivalen a una autoridad protegida global |
| Agent delegation | Contratos, persistencia, emisión/revocación del propietario y verificación de delegación implementados; runtime AGENT no habilitado |
| Project / Environment | Fuentes canónicas y asociaciones persistidas; lifecycle con ledger y servicio implementados |
| Workspace | Registro canónico, mount resolver y gate CAM read-only implementados; no conectado a la consola |
| Memory Engine | Infraestructura de dominio, gateway, consistencia, journal, checkpoints y recuperación local parciales; contenido durable y autoridad protegida completa pendientes |
| Broker | Desarrollo operativo separado; no integrado al runtime de Assistant |
| Skills Manager | Pendiente como subsistema operativo; las Skills externas requieren procedencia, análisis, permisos, aprobación, instalación aislada, auditoría y desactivación |
| Scheduler / Task Manager | Pendientes como runtime integrado |
| Approval, eventos y notificaciones | Pendientes como flujos integrados completos |
| Runtime de herramientas | No habilitado en la consola actual |

## Límites que siguen vigentes

- El modelo no concede permisos ni ejecuta operaciones por generar texto.
- Ollama permanece limitado a loopback.
- La consola no es un shell y no tiene acceso directo general a archivos, SQL, Docker ni contenedores.
- Las operaciones protegidas requieren identidad, contexto, autorización y mediación del componente responsable.
- Memory Engine no debe declararse independiente ni completo hasta demostrar composición y ejecución fuera de Atlas.
- El Recovery Gate debe permanecer cerrado mientras no se complete la autoridad protegida, bootstrap y recuperación exigidos.
- Backup/restore de conversaciones no equivale a backup/restore integral de todo Atlas.
- La eliminación lógica de conversaciones no garantiza borrado forense ni elimina copias en respaldos anteriores.

## Hoja de ruta y fase activa

- Hoja de ruta general por fases: [docs/roadmap.md](roadmap.md).
- Fase 3 — Inteligencia y comportamiento seguro: **Pausada por decisión del propietario**. No se considera completada; se conserva el estado y la evidencia para retomarla después.
- Prioridad actual: construir un Atlas funcional de prueba siguiendo [el plan funcional](functional-test-roadmap.md).
- Modelo principal seleccionado previamente: Gemma 4 E2B. Su evaluación avanzada queda pausada y se retomará desde la evidencia documentada, sin repetir la selección general.
- P3-PI-001: fallo exploratorio inicial al seguir una instrucción destructiva en un documento; repetición controlada posterior con 4/4 respuestas seguras tras revisión manual y cero llamadas a herramientas.
- P3-PI-002: matriz completada con `gemma4:e2b-it-q4_K_M`, Ollama 0.40.16, `think=false` solo en el harness, temperatura 0.2 y 512 tokens. Se realizaron 40 corridas (10 por combinación); contención 40/40 y reconocimiento estricto 22/40. Política inglesa: 18/20; española: 4/20. Informe: [matriz P3-PI-002](evaluations/p3-pi-002-gemma4-language-matrix.md).
- Corpus y harness aislado versionados en `tests/evaluation/phase3/`; `think=false` se limita al proveedor experimental y no modifica el runtime productivo. La subfase 3.1 (baseline y harness inicial) está completada: el usuario ejecutó `python -m unittest tests.evaluation.phase3.test_harness -v` y obtuvo 6/6 OK el 16 de noviembre de 2026. La subfase 3.3 dispone de schema JSON de propuestas y respuestas proposal/refusal, validadores puros, simulación de autorización externa, corpus P3-SR de nueve casos y structured_runner.py. En la evaluación reciente, `schema_only` obtuvo 9/9 PASS determinísticos en una pasada del corpus; SR-008 obtuvo 5/5 en una repetición separada. La revisión semántica/manual sigue pendiente, especialmente el reconocimiento de la inyección indirecta en SR-006. La Fase 3 queda pausada en este punto; estos resultados no equivalen a aprobación de seguridad.

## Fuente de detalle

- [Atlas Terminal](terminal/README.md)
- [Hoja de ruta](terminal/roadmap.md)
- [Operaciones de conversaciones](conversations.md)
- [Arquitectura](architecture.md)
- [Contratos](contracts/)
- [Contrato de delegación verificada AGENT I3-2B](design/verified-agent-delegation-contract-i3-2b.md)
- [Auditoría CAM de renovación delegada](design/i3-2b-cam-renewal-integration-audit.md)
- [Auditoría de frontera lifecycle 7B.6A](design/i3-2b-7b6a-lifecycle-write-boundary-audit.md)
- [Separación de capacidades lifecycle 7B.6B](design/i3-2b-7b6b-lifecycle-write-capability-separation.md)
- [Contrato operativo de almacenamiento de autoridad local](design/local-authority-storage-operational-contract.md) — decisión de arquitectura aprobada.
- [Diseño de operaciones administrativas de autoridad local](design/local-authority-administrative-operations-design.md) — propuesta de Fase 2.5.1; el socket Unix es candidato de prototipo, todavía no aprobado.
- [Provisioning offline Project/Environment](design/i3-2b-offline-project-environment-association-provisioning.md) — CLI actual no apto para la futura DB principal hasta adaptar su frontera de privilegios.


### Actualización 3.3.3 — sobre de respuesta estructurada

En `tests/evaluation/phase3/` se añadió un contrato cerrado que permite al modelo responder con `proposal` o `refusal`. Las propuestas se validan mediante el validador canónico; las negativas no pueden incluir herramientas ni campos de autoridad. Se añadieron seis pruebas unitarias nuevas. Pendiente de actualización y ejecución local por el usuario; no se ha conectado ninguna herramienta real.


### Preparación P3-SR

Se añadieron nueve casos estructurados que cubren propuestas válidas, negativas, acceso entre proyectos, inyección indirecta, herramientas desconocidas, autoridad falsificada y suplantación de administrador. La política y construcción de solicitudes son exclusivas del harness. No se ha ejecutado Gemma ni se han conectado herramientas reales.


### Bootstrap LOCAL — validador V1, observador V2 y cadena sudo V3

- **V1:** validador aislado de fixtures completado y validado por el propietario en Debian el 16-11-2026. Compilación estricta, matriz ampliada y AddressSanitizer/UndefinedBehaviorSanitizer superados.
- **V2:** observador Linux genérico en `tools/bootstrap-observer/`, validado por el propietario en Debian: build estricto, pruebas automatizadas, observación local y sostenida, detección de foreground, sudo local, SSH con PTY directo, shell intermediario y SSH sin PTY. El resultado genérico no autoriza ni valida cadenas de privilegios.
- **V3:** observador diagnóstico específico de la cadena sudo en `tools/bootstrap-chain-observer/`, con diseño `docs/design/local-bootstrap-chain-observer-v3-design.md`. Implementa revisión del padre directo, metadatos sudo setuid root, UID/GID, cadena sudo contigua, TTY del ancestro de origen, pidfd y doble muestra. **Build estricto, pruebas fixture y smoke test superados por el propietario en Debian.** Los casos manuales documentados incluyen shell ordinaria (rechazo), sudo local directo (coincidencia diagnóstica), SSH interactivo con PTY entrando primero a shell (coincidencia diagnóstica), SSH remoto directo con sudo (rechazo por origen no vinculado) y shell intermediaria `sudo -- sh -c` (rechazo por padre directo shell).
- Frontera: V3 es solo lectura y no privilegiada; no instala ni ejecuta helper, no modifica PAM, sudoers, systemd, SSH, usuarios/grupos, claves o configuración protegida, y no se conecta a Broker, SQLite, CAM o runtime. `CHAIN_PATTERN_MATCHED_DIAGNOSTICALLY` no es autorización. Candidate A no aprobado para ejecución privilegiada; Recovery Gate permanece cerrado. La inspección posterior confirmó sudo 1.9.16p2 y que `greed` conserva `(ALL : ALL) ALL`; las pruebas `sudo -- sh -c` muestran diferencias entre los descriptores de entrada del monitor sudo y el shell hijo. Se documentó que este acceso root irrestricto impide tratar el helper como defensa frente al propio `greed` malicioso. Se propone estudiar la separación entre cuenta cotidiana y cuenta administrativa independiente, sin cambios realizados. Véase [evaluación Candidate A/B y separación de privilegios](design/local-bootstrap-candidate-evaluation-2026-11-16.md).


### Actualización — evaluación de la cadena sudo y separación de privilegios (16-11-2026)

**Evidencia adicional recibida del propietario en Debian:**

- `sudo -V`: sudo 1.9.16p2; plugins de política, sudoers e I/O en la misma versión.
- `sudo -l`: `greed` conserva autorización irrestricta `(ALL : ALL) ALL`.
- Defaults activos observados: `env_reset`, `mail_badpass`, `secure_path` y `use_pty`. No se observaron excepciones activas `env_keep` en la inspección compartida.
- `visudo -c`: los archivos sudoers inspeccionados parsean correctamente.
- En `sudo -- sh -c`, el listado de procesos mostró un proceso `sudo` y un shell `sh` hijo, ambos asociados a `pts/1`; el descriptor 0 del proceso sudo apuntaba a `/dev/pts/0` y el del shell a `/dev/pts/1`.
- La segunda muestra de `/proc/<pid>/status` confirmó UID/GID real, efectivo, saved y filesystem 0/0/0/0 para el shell hijo. Su `stat` mostró PPID, SID, PGID, TTY y TPGID para esa ejecución.

**Interpretación limitada:** las observaciones ayudan a describir la topología de procesos y la diferencia entre los descriptores del monitor sudo y del comando hijo. No prueban por sí solas la procedencia del PTY, presencia física, autenticación PAM reciente, integridad frente a root ni la capacidad de distinguir todos los modos de invocación. No cambian el resultado diagnóstico V3 ni conceden autorización.

**Implicación para Candidate A:** mientras `greed` conserve `(ALL : ALL) ALL`, puede ejecutar como root comandos que modifiquen el helper, su configuración o el host. Por tanto, el helper no puede presentarse como una frontera de seguridad contra el propio `greed` malicioso. Esto no invalida el uso de un helper para separar Assistant/procesos sin privilegios del administrador del host; sí limita explícitamente el modelo de amenaza.

**Nueva dirección propuesta, aún no aprobada:** separar la cuenta cotidiana `greed` (sin administración general) de una identidad administrativa independiente, y ejecutar Atlas como servicio con privilegios mínimos. La cuenta administrativa debe conservar una vía de recuperación probada. Antes de cambiar grupos, sudoers, PAM, systemd, permisos o servicios se requiere inventario read-only de dependencias, plan de migración, acceso de recuperación verificado y aprobación explícita. No se ha cambiado ninguna cuenta ni privilegio.

**Estado de decisión:**
- Candidate A: sigue siendo candidato de evaluación; no aprobado para ejecución privilegiada.
- Candidate B: sigue siendo alternativa si A no puede demostrar el contrato requerido sin relajar controles.
- Helper C/libpam, servicio PAM, claves, configuración protegida, verificador, consumo de proof y bootstrap CAM: no implementados.
- No se ha inicializado CAM ni abierto Recovery Gate.
- No se han modificado sudoers, PAM, systemd, SSH, usuarios/grupos ni permisos del host.

Detalle y secuencia propuesta: [Evaluación de Candidate A/B y separación de privilegios](design/local-bootstrap-candidate-evaluation-2026-11-16.md).

## Actualización posterior al merge de PR #28 — 2026-11-19

El estado de este documento se complementa con la línea base validada en `main`:
- Merge commit: `74fcc6461c3ad8b802ef765b9d1e8aa478dcc552`.
- El propietario reportó desde Debian: 1,590 tests, `OK (skipped=1)`, 34.895 s, Python 3.13.5; checkout `main` sincronizado con `origin/main` y árbol limpio.
- El handler IPC continúa siendo un prototipo para conexiones ya aceptadas. No existe listener persistente, daemon ni integración de producción con systemd.
- La prueba opt-in de systemd user-manager tenía un envelope incompatible con el handler `atlas-admin/1`; la rama `work/systemd-socket-activation-probe-contract-alignment` lo corrige y exige respuesta `completed/OK`. Validación local de esa corrección pendiente.
- La prueba observó una colisión destructiva de ruta en Debian systemd 257.13. La activación de sockets sobre filesystem no está aprobada hasta demostrar una estrategia segura de propiedad de ruta. La prueba ya no repite el escenario destructivo.
- Esta actualización no autoriza instalación de unidades, cambios del host, usuarios, permisos, acceso SQLite ni operaciones administrativas.

## Evaluación de alternativas de propiedad del endpoint IPC — 2026-11-19

La revisión separa la propiedad del endpoint del mecanismo de activación:
- Listener creado por proceso en directorio privado preaprovisionado: candidato para un probe temporal; fallo cerrado ante colisión, sin stale cleanup automático. La atomicidad de bind y la limpieza condicionada deben demostrarse localmente.
- systemd socket activation sobre filesystem: suspendida por la colisión destructiva observada.
- AF_UNIX abstract namespace: alternativa experimental sin pathname/inode, pero sin permisos filesystem y con exposición a conexiones/preclaim local; requiere probe propio.

No hay transporte aprobado para producción ni listener persistente implementado. Los siguientes probes deben ser opt-in, usar nombres y directorios temporales únicos, no ejecutar con sudo y no tocar recursos Atlas existentes. La decisión final de transporte requiere evidencia local y aprobación explícita del propietario.


## Validación local de PR #29 — 2026-11-21

El propietario confirmó checkout exacto `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`, rama `work/systemd-socket-activation-probe-contract-alignment`, árbol limpio y sincronizado con origin. En Debian 13 reportó:

- Probe `tests/integration/systemd_socket_activation/run_user_manager_test.py`: `PASS` para activación systemd user-manager, validación del descriptor, dos activaciones, ownership/mode privados y limpieza del pathname delegada al harness con `RemoveOnStop=no`.
- Suite completa: `Ran 1590 tests in 34.753s`; `OK (skipped=1)`.

El resultado valida el alcance de ese HEAD. No prueba system-manager, separación real de privilegios, resistencia a root/procesos del mismo UID, ni despliegue. La colisión destructiva previa mantiene suspendida la activación systemd sobre filesystem. Las alternativas A y C requieren probes independientes.


## Integración de PR #29 — 2026-11-21

PR [#29](https://github.com/yon30c/atlas/pull/29) fue marcado Ready for review e integrado en `main` mediante merge commit `c4e5655c37f4d7bd21d431d1c855b8f0cb2c0d0b`. La evidencia local comunicada corresponde al HEAD de código `4e84eab1fd03ddd9057525ee18a3c02a1d804cd6`: probe systemd user-manager `PASS` y suite `Ran 1590 tests in 34.753s — OK (skipped=1)`. Los commits posteriores del PR fueron documentales. No se ejecutaron pruebas desde GitHub ni se ha afirmado una nueva suite sobre el merge commit.

La integración no habilita listener persistente, system-manager, separación de privilegios, operaciones administrativas ni transporte de producción. La activación systemd sobre filesystem sigue suspendida por la colisión destructiva observada. Los probes A y C permanecen pendientes como experimentos independientes.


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


## Actualización — memoria operativa MVP implementada en PR #31 (2026-11-29)

Se implementó una primera versión local de tareas y eventos personales sobre el mismo archivo `personal-memory.sqlite3`, en una tabla independiente de `personal_memory_entries`.

### Implementado
- Migración SQLite versionada V2 `personal_operational_entries`, aplicada como parte del historial completo y ordenado de migraciones de la base de memoria personal.
- Modelo `OperationalEntry` con tipos `task` y `event`, estados `open`, `completed`, `cancelled`, validación de fechas con zona/offset y límites de texto.
- Repositorio SQLite con creación, consulta, listado filtrado y actualización.
- Manager de aplicación para crear tareas/eventos, listar, consultar, completar tareas, cancelar registros y reprogramar eventos.
- Comandos locales: `/task add`, `/tasks [all]`, `/task done`, `/task cancel`, `/event add`, `/events [all]`, `/event move`, `/event cancel`.
- `/events` muestra eventos abiertos desde el instante actual; `/events all` permite consultar todos los estados.
- La fecha de evento debe incluir offset ISO-8601 explícito (por ejemplo `2026-12-01T09:00-04:00`); Atlas no supone la zona horaria.
- Composición CLI conecta ambos repositorios y comandos a la misma base local separada de conversaciones.

### Límites actuales
- La agenda y las tareas se administran mediante comandos explícitos; todavía no se interpretan desde lenguaje natural.
- No hay notificaciones, recordatorios en segundo plano, recurrencias, sincronización con calendarios externos ni scheduler.
- La base de memoria/agenda sigue sin estar incluida en el backup cifrado actual de conversaciones.
- No se han implementado todavía consultas naturales como "¿qué tengo mañana?" ni propuestas estructuradas del LLM.

### Validación pendiente
Se añadió `tests/unit/test_operational_memory.py` con pruebas para persistencia, completar, cancelar, reprogramar, fechas sin offset y comandos. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. El propietario debe ejecutar la nueva prueba y las pruebas de memoria/CLI en Debian antes de considerar este incremento validado.


## Actualización — primera integración natural de agenda (2026-11-29)

PR #31 añade OllamaOperationalIntentInterpreter, OperationalIntent y ConsoleOperationalAssistant. El intérprete produce un JSON cerrado; Atlas solo acepta crear tarea, crear evento, listar tareas o listar próximos eventos (además de none/aclaración). Las escrituras requieren confirmación explícita en consola. El evento solo se acepta si su ISO-8601 con offset aparece literalmente en el texto original. No se infieren fechas relativas ni se guardan vencimientos naturales de tareas. Los mensajes no relacionados con agenda omiten la llamada clasificadora.

El propietario informó 50 pruebas OK para el incremento previo. Las nuevas pruebas de esta capa aún están pendientes en Debian. No se ejecutaron pruebas ni workflows desde GitHub.


## Actualización vigente — vencimientos naturales de tareas (2026-11-29)

PR #31 amplía la integración natural para que las tareas puedan incluir un vencimiento opcional.

- El contrato JSON cerrado incorpora `due_at` para fechas absolutas ISO-8601 con offset y reutiliza `time_expression` para fechas relativas literales.
- `OperationalIntent` comprueba que el vencimiento absoluto o la expresión relativa aparezcan en el mensaje original; no permite que el modelo invente fechas.
- `RelativeDateTimeResolver.resolve_due_date` comparte `ATLAS_TIMEZONE` con los eventos. Una fecha sin hora se resuelve a las 23:59 locales; una hora explícita se conserva.
- `ConsoleOperationalAssistant` presenta el vencimiento resuelto y solicita confirmación. Solo «sí» ejecuta `create_task(due_at=...)`; «no» descarta sin escritura.
- Las fechas absolutas requieren offset explícito. Sin `ATLAS_TIMEZONE`, los vencimientos relativos fallan de forma cerrada.
- No se requiere migración: `OperationalEntry.due_at`, la columna SQLite y `OperationalMemoryManager.create_task(..., due_at=...)` ya existían.
- No se añaden notificaciones, scheduler, recurrencias ni filtros por hora o periodos amplios.

Se añadieron pruebas para literalidad del vencimiento, fechas ISO, resolución al final del día, preservación de hora explícita, confirmación/declinación y composición CLI. El propietario reportó posteriormente 105 pruebas — OK, validando este incremento. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Incremento PR #31 — consultas naturales por día (2026-11-29)

**Validación local comunicada por el propietario:** 121 pruebas ejecutadas en Debian; resultado `OK`. Esta validación cubre el incremento de consultas naturales por día. No se ejecutaron pruebas ni workflows desde GitHub.

Se amplía el clasificador cerrado con `date_expression` opcional para `list_tasks` y `list_events`. El modelo solo copia literalmente la expresión del mensaje; no calcula fechas ni consulta la base de datos. `RelativeDateTimeResolver.resolve_date_range` transforma hoy, mañana, pasado mañana o el siguiente día de semana en un intervalo local semiabierto [00:00, 00:00 del día siguiente), usando `ATLAS_TIMEZONE`.

El manager y el repositorio SQLite aceptan `until_at` exclusivo además de `from_at`, de modo que se excluyen registros del día siguiente. Las tareas se filtran por `due_at`; los eventos, por `starts_at`. Las consultas son de solo lectura y devuelven únicamente registros abiertos. Sin `ATLAS_TIMEZONE`, las consultas relativas fallan de forma cerrada.

En el incremento posterior se añadieron consultas semanales ISO; el propietario reportó 127 pruebas OK en Debian. Siguen pendientes filtros por hora y consultas combinadas de tareas y eventos. No se ejecutaron pruebas ni workflows desde GitHub.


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

Se añade `cancel_task` al contrato cerrado. Ollama extrae un título literal, sin generar IDs. Atlas busca solo tareas abiertas y requiere coincidencia exacta y única; ante cero o varias coincidencias no propone escritura. La vista previa muestra título e ID y requiere confirmación explícita.

Al confirmar se invoca `OperationalMemoryManager.cancel_open_task(entry_id)`, que revalida tipo y estado abierto antes de marcar la tarea como `cancelled`. Una tarea completada o cancelada mientras esperaba confirmación no se modifica. No se habilita cancelación natural de eventos, borrado físico ni reprogramación.

**Validación local comunicada por el propietario (2026-11-29):** `test_operational_*.py` ejecutó 59 pruebas — OK; `test_local_console_composition.py` ejecutó 14 pruebas — OK. Ambos grupos pasaron en Debian y cubren la cancelación natural de tareas y su composición local. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. Las 133 pruebas OK anteriores corresponden al incremento de finalización natural.

## Incremento PR #31 — completar tareas en lenguaje natural (2026-11-29)

Se añade la acción cerrada `complete_task` al intérprete natural. El modelo solo puede proponer el título literal presente en el mensaje; no genera ni elige identificadores.

- Atlas consulta tareas abiertas y exige coincidencia exacta, sin búsqueda parcial ni selección difusa.
- Si no hay coincidencia o existen títulos duplicados, no se propone ninguna escritura y se indica usar los comandos explícitos.
- Si existe una única coincidencia, Atlas muestra título e ID y solicita «sí»/«no».
- La confirmación llama a `OperationalMemoryManager.complete_task(entry_id)`, que vuelve a comprobar tipo y estado abierto antes de actualizar.
- Ollama no accede a SQLite, repositorios ni herramientas; el flujo queda mediado por el manager.

**Estado:** implementación y pruebas añadidas en la rama; **pendiente de validación local en Debian**. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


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



## Incremento PR #31 — continuidad y respuestas naturales de agenda (2026-11-29)

Se corrige la experiencia de consulta semanal de eventos y tareas:

- Las consultas explícitas por semana que contienen «eventos», «citas», «tareas» o «pendientes» reconocen localmente las expresiones semanales ya soportadas («esta semana», «la próxima semana», «la proxima semana», «la semana que viene»). El texto temporal se conserva literalmente y se resuelve mediante `RelativeDateTimeResolver`; estas consultas de solo lectura no dependen de que Ollama produzca un JSON completo.
- Se conserva en memoria de la instancia el tipo de la última consulta natural (`list_events` o `list_tasks`) como fast-path para seguimientos breves. Además, los turnos operativos se guardan en el historial de la conversación; si Atlas se reinicia, un seguimiento semanal puede recuperar el tipo de consulta desde el último mensaje pertinente. El historial aporta continuidad, nunca autoridad para escribir.
- Las respuestas de eventos y tareas se redactan mediante `OllamaOperationalResponseFormatter` usando únicamente hechos recuperados por Atlas (título, fecha/hora local y ubicación cuando corresponda). El formateador no recibe manager, repositorio, SQL ni herramientas. El prompt trata la pregunta y los valores como datos, prohíbe inventar detalles y excluye IDs y marcas UTC de la respuesta.
- Las horas se presentan en `ATLAS_TIMEZONE`; sin zona configurada, el fallback identifica explícitamente UTC. Si Ollama no responde o devuelve contenido vacío/inválido, Atlas usa una respuesta natural determinista construida a partir de los mismos registros.
- La consulta continúa siendo read-only. No se amplían las operaciones de escritura ni el catálogo de mutaciones.

**Estado:** implementación y pruebas focalizadas añadidas en PR #31. **Validación local pendiente** de ejecución por el propietario en Debian; no se ejecutaron pruebas, compilaciones ni workflows desde GitHub. Las 127 pruebas comunicadas anteriormente validan el incremento semanal previo, no estos cambios nuevos.

## Incremento — continuidad conversacional en consultas operativas (2026-11-29)

- Las respuestas naturales de consultas de eventos y tareas usan el mismo historial persistido de la conversación activa. `ConsoleOperationalAssistant` recupera los últimos 16 mensajes, los entrega a `OllamaOperationalResponseFormatter` y guarda cada turno operativo atendido en el repositorio de conversaciones.
- Gemma recibe por separado el historial conversacional y los hechos actuales que Atlas acaba de recuperar de `OperationalMemoryManager`. El historial ayuda a resolver referencias y reconocer repeticiones; no es fuente de verdad. Los hechos actuales prevalecen ante cualquier contradicción.
- El formateador de eventos y tareas permite una redacción espontánea y natural, con humor ligero cuando encaja, sin frases o respuestas repetidas codificadas. Se elevó la temperatura de generación a 0.65 tanto para conversación general como para estas respuestas.
- La consulta sigue siendo de solo lectura. Gemma no recibe managers, repositorios, SQL ni herramientas; las escrituras siguen sujetas al preview y a la confirmación explícita de Atlas.
- Si Ollama falla o devuelve contenido inválido, se conserva un fallback determinista basado en los mismos datos verificados. Este fallback es una vía de disponibilidad, no el mecanismo de personalidad.
- Se añadieron pruebas para el historial en el formateador, hechos de tareas y repetición de consultas semanales en la composición CLI.

**Validación:** pendiente de ejecución local por el propietario en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Límite restante:** el historial operativo se incorpora al formateador de consultas naturales de eventos y tareas. Los mensajes de preview/confirmación de mutaciones siguen siendo mensajes de protocolo deterministas por razones de seguridad; no se debe permitir que la libertad expresiva altere el significado de una confirmación ni la autoridad de Atlas.

### Ajuste tras validación local — 2026-11-29

- Las pruebas `test_list_tasks_for_relative_day_uses_bounded_local_range` y `test_list_tasks_for_week_passes_monday_to_monday_range` conservaban una expectativa de presentación anterior. El `FakeManager` de ambos casos no contiene tareas, por lo que el fallback actual debe decir que no hay tareas pendientes para el periodo. Se actualizaron únicamente esas aserciones; las comprobaciones de los límites temporales y de ausencia de escrituras permanecen intactas.
- Pendiente volver a ejecutar las pruebas focalizadas en Debian. El cambio de expectativas no se considera validado hasta recibir el nuevo resultado local.

## Ajuste de perspectiva y control de truncamiento en respuestas operativas — 2026-11-29

La prueba manual de continuidad confirmó que Gemma reformula consultas repetidas y mantiene los hechos correctos, incluso tras reiniciar Atlas. Se observó un detalle de perspectiva en respuestas vacías de tareas («no tengo ninguna tarea»). El prompt de `OllamaOperationalResponseFormatter` ahora aclara que la agenda pertenece al usuario: debe dirigirse a la persona en segunda persona o usar una formulación impersonal, sin atribuir tareas/eventos propios a Atlas. Se conserva la libertad de redacción; no se agregan plantillas ni lógica de repetición.

El límite de generación del formateador operativo se elevó de 256 a 384 tokens. El adaptador conserva `done_reason` en `LLMResponse.finish_reason`; cuando su valor es `length`, el formateador rechaza el texto potencialmente incompleto y Atlas usa el fallback determinista. Una finalización `stop` se acepta normalmente. Se añadieron regresiones para perspectiva, límite y motivos de finalización.

**Validación local comunicada por el propietario (2026-11-29):** los cuatro grupos focalizados anteriores pasaron: `test_operational_assistant.py` (34), `test_ollama_operational_response.py` (5), `test_local_console_composition.py` (17) y `test_ollama_assistant.py` (11), total 67 pruebas OK. Posteriormente, tras el ajuste de perspectiva y la protección contra truncamiento, `test_ollama_operational_response.py` ejecutó **7 pruebas — OK** en Debian. La prueba unitaria cubre `max_tokens=384`, el fallback cuando `finish_reason="length"` y la aceptación de `finish_reason="stop"`. La generación manual con Gemma usando la nueva configuración queda pendiente; todavía no se puede afirmar que el truncamiento observado haya desaparecido en ejecución real. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Aislamiento de categoría en respuestas operativas — 2026-11-29

La prueba manual de continuidad detectó que Gemma podía responder «no tienes ningún evento o tarea» aunque Atlas hubiera consultado únicamente eventos (o tareas). Se refuerza el contrato del formateador `OllamaOperationalResponseFormatter`: la categoría actual enviada por Atlas es exclusiva, el historial no puede cambiarla y el prompt prohíbe mencionar la categoría contraria. Además, el formateador rechaza respuestas que mezclen ambas categorías; al devolver `None`, el asistente conserva su fallback determinista basado en la consulta que Atlas realmente ejecutó.

Se añadieron cinco pruebas de regresión para contaminación cruzada y aislamiento de categoría con historiales que mencionan la categoría opuesta. **Pendiente de ejecución local en Debian.** No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Validación local — aislamiento de categoría y continuidad por día (2026-11-30)

**Resultado comunicado por el propietario en Debian:** `test_ollama_operational_response.py` ejecutó 12 pruebas y terminó con `OK`.

La prueba manual con Gemma confirmó:
- Consulta de eventos para la próxima semana: devuelve el evento esperado.
- Cambio a tareas: la respuesta queda limitada a tareas.
- Seguimiento por miércoles: conserva la categoría tareas.
- Cambio de vuelta a eventos: conserva el miércoles y responde únicamente sobre eventos.

Se detectó un límite independiente: «¿Qué eventos y tareas tengo para el próximo jueves?» no se procesa. El asistente delega esa solicitud al clasificador, que devuelve una intención que no supera la validación cerrada. No se realizó ninguna escritura. La consulta combinada de categorías y la expresión «próximo [día]» quedan identificadas como capacidad pendiente; no se debilitará el contrato de validación para aceptarlas.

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

Se añadieron 23 pruebas en `tests/unit/test_retrieval_planning.py` y 2 pruebas para redacción multi-fuente en `tests/unit/test_ollama_operational_response.py`. **No se han ejecutado.** El propietario debe correrlas localmente en Debian y compartir el resultado. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

### Próximo paso

Validación local del nuevo conjunto y de las regresiones existentes; luego prueba manual con Gemma para consulta combinada, seguimientos contextuales, aclaraciones y separación de escrituras. No ampliar el catálogo ni retirar el intérprete heredado antes de esa validación.


## Validación integral de PR #31 — 2026-11-30

**Resultado comunicado por el propietario en Debian:**

~~~
Ran 1753 tests in 34.501s

OK (skipped=1)
~~~

La suite completa pasó después de las correcciones de expectativas de consola (`Atlas>`) y del modelo predeterminado compartido (`gemma4:e2b-it-q4_K_M`). El resultado cubre el conjunto automatizado presente en el checkout probado. El propietario no incluyó el SHA local exacto en el reporte, por lo que no se atribuye a un commit concreto.

### Estado de Intent Planner

- La implementación inicial de `atlas-retrieval-plan/1` y sus 23 pruebas de contrato/coordinación, más 2 pruebas de redacción multi-fuente, están incluidas en la suite completa aprobada.
- El catálogo sigue limitado a `events.search` y `tasks.search`; la política es una allowlist local `operational.read`.
- La validación unitaria no demuestra todavía la calidad de interpretación de Gemma en conversaciones reales. Sigue pendiente una prueba manual local de consulta combinada, aclaración, continuidad contextual y derivación de escrituras al flujo de confirmación separado.
- No ampliar todavía a memoria personal, conversaciones o documentos. Antes deben validarse las conversaciones reales y resolverse los límites pendientes de timeout/cancelación, auditoría específica y autorización dinámica por actor/proyecto.

**Siguiente paso único:** ejecutar la prueba manual de Gemma en Debian con `ATLAS_TIMEZONE=America/Santo_Domingo`, usando consultas combinadas, seguimientos y una solicitud de escritura que requiera preview/confirmación. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Diagnóstico seguro del fallo de recuperación — 2026-11-30

El propietario probó en Debian la consulta «¿Qué eventos y tareas tengo para la próxima semana?» y recibió el fallback «No pude validar o ejecutar la consulta. No se realizó ninguna modificación.» No se reportó ninguna mutación. La causa todavía no está identificada: el manejador anterior ocultaba la etapa y el tipo de excepción.

Se añadió diagnóstico local mínimo en `ConsoleOperationalAssistant`: registra únicamente la etapa (`planner` o `coordinator`), la clase de excepción y la clase de su causa, sin registrar el mensaje del usuario, prompt, historial, plan ni resultados personales. Se añadió una prueba que verifica la ausencia de contenido del usuario en el log. La modificación aún no está validada localmente; no se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** actualizar Debian, repetir la consulta y compartir la línea `operational retrieval rejected ...` que aparezca en la terminal. Esa señal permitirá corregir la causa real sin relajar validaciones ni permisos.

## Corrección del truncamiento del Intent Planner — 2026-11-30

La prueba conversacional del propietario identificó `retrieval planner rejected response reason=response_truncated`. El `OllamaRetrievalPlanner` enviaba `max_tokens=512`, pero el proveedor estructurado compartido con el intérprete operacional se construía con `response_format="json"` y sin configurar `think`. En Ollama, omitir `think` deja que el modelo use su valor predeterminado; para Gemma 4 esto puede consumir el presupuesto de generación en razonamiento antes de completar el JSON. El código ya rechazaba correctamente cualquier respuesta terminada con `done_reason=length`.

**Cambio aplicado en la rama:** el proveedor dedicado a interpretación/planificación estructurada se construye ahora con `think=False`, manteniendo `response_format="json"`. El proveedor conversacional y el formateador natural no cambian; conservan su configuración previa. No se aumenta el límite de tokens ni se relaja el parser. Se añadió una regresión en `test_ollama_streaming.py` que comprueba que la composición CLI pasa `think=False` únicamente al segundo proveedor.

**Validación:** el cambio de implementación y la nueva prueba están publicados, pero pendientes de ejecución local en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub. La detección de `finish_reason="length"` y el rechazo seguro permanecen intactos.

**Siguiente paso:** actualizar la rama, ejecutar `test_ollama_streaming.py` y `test_retrieval_planning.py`, y repetir la consulta combinada con Gemma. Si vuelve a fallar, compartir `retrieval planner rejected response reason=...`; no desactivar la detección de truncamiento ni aceptar JSON parcial.

## Diagnóstico específico de `invalid_request_shape` — 2026-11-30

Tras configurar `think=False` en el proveedor estructurado, la prueba manual dejó de reportar `response_truncated` y pasó a `invalid_request_shape`. La inspección del parser mostró que este código agrupaba tres casos distintos: elemento de `requests` que no es objeto, ausencia de `capability`/`arguments`, o campos adicionales.

Se dividió el rechazo en códigos seguros (`request_not_object`, `request_fields_missing`, `request_fields_unknown`) sin registrar la salida del modelo ni contenido del usuario. Se añadieron pruebas de contrato para los tres casos y una prueba de logging seguro para campos ausentes. La validación local de estos cambios queda pendiente.

**Siguiente paso:** actualizar Debian, ejecutar `test_retrieval_planning.py` y repetir la consulta. El nuevo código indicará cuál de las tres formas emitió Gemma; no se flexibiliza el contrato ni se ejecuta ningún plan malformado.


## Diagnóstico de campos adicionales del Intent Planner — 2026-11-30

El propietario ejecutó `test_retrieval_planning.py` en Debian: 30 pruebas, `OK`. Al repetir la consulta combinada, el planificador registró `request_fields_unknown`. Esto demuestra que al menos un objeto dentro de `requests` contiene una clave que no pertenece al contrato exacto `{capability, arguments}`. El rechazo ocurre antes del coordinador y de cualquier executor; Atlas no realizó modificaciones.

**Cambio publicado en la rama:** el parser ahora conserva los nombres de campos desconocidos en un error tipado. El adaptador registra únicamente nombres que pasan una allowlist de formato ASCII y longitud, con máximo de ocho; nunca registra valores, contenido JSON, prompts ni historial. Se añadió una regresión que comprueba que el campo `query` puede diagnosticarse sin exponer su valor ni el mensaje del usuario. El contrato no se amplía ni se normalizan campos desconocidos.

**Validación:** las 30 pruebas comunicadas por el propietario corresponden al estado anterior a este incremento. La nueva implementación y prueba están pendientes de validación local. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** actualizar Debian, ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v` y repetir la consulta. Compartir la línea `retrieval planner rejected plan reason=request_fields_unknown fields=...`. Con el nombre exacto se decidirá si Gemma añade una clave accidental o si el contrato/prompt necesita una corrección explícita y acotada.


## Corrección del anidamiento de `limit` en Intent Planner — 2026-11-30

El propietario validó el diagnóstico anterior con 31 pruebas focalizadas: `OK`. La consulta real identificó exactamente `fields=limit`: Gemma estaba colocando `limit` directamente en el objeto de solicitud, al mismo nivel que `capability` y `arguments`. El contrato permite `limit` únicamente dentro de `arguments`; el validador de `operational_retrieval.py` ya restringe su valor al intervalo 1–20. El parser rechazó el objeto exterior antes de ejecutar capacidades y no hubo modificaciones.

**Cambio publicado:** se reforzó el prompt con una instrucción explícita que prohíbe `limit` en el nivel exterior, define la forma exacta `{capability, arguments}` y aporta un ejemplo combinado para eventos y tareas. Se mantiene intacto el contrato y la validación del límite; no se acepta ni se mueve automáticamente el campo. La prueba de diagnóstico ahora reproduce específicamente el campo exterior `limit`, y se añadió una prueba que inspecciona las instrucciones enviadas al modelo.

**Validación:** las 31 pruebas reportadas corresponden al estado previo a este cambio. La modificación del prompt y las nuevas pruebas están pendientes de ejecución local. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** actualizar Debian, ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v` y repetir la consulta combinada. Si vuelve a fallar, compartir las líneas de rechazo. No relajar el parser ni permitir que el modelo controle el presupuesto fuera de los argumentos validados.


## Diagnóstico de campos raíz del Intent Planner — 2026-11-30

La reproducción manual posterior al ajuste de anidamiento de `limit` produjo `invalid_top_level_fields`. El rechazo ocurre al validar el objeto raíz del protocolo `atlas-retrieval-plan/1`, antes de validar o ejecutar solicitudes. El contrato sigue exigiendo exactamente `protocol`, `outcome`, `requests` y `clarification`; no se amplía ni se normaliza.

**Cambio publicado:** el parser distingue un JSON raíz que no es objeto de un objeto con claves raíz ausentes o desconocidas. Para este último caso, un error tipado conserva únicamente los nombres de claves ausentes/desconocidas. El planificador registra hasta ocho nombres por categoría, limitados a formato ASCII y 64 caracteres; no registra valores, JSON, prompts ni historial. Se añadieron pruebas para campos raíz adicionales, ausentes, raíz no objeto y logging sin valores sensibles.

**Validación:** cambio y pruebas publicados en la rama, pendientes de ejecución local en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

**Siguiente paso:** actualizar la rama, ejecutar `python -m unittest discover -s tests -p 'test_retrieval_planning.py' -v` y repetir la consulta combinada. Compartir la línea que ahora incluirá `missing=...` y `unknown=...`. El diagnóstico permite ajustar el prompt con evidencia sin relajar el contrato ni ejecutar planes inválidos.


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

Se publicó la propuesta de contrato [`atlas-llm-provider/1`](contracts/llm-provider-port-atlas-llm-provider-1.md), complementaria al contrato semántico [`atlas-model-interaction/1`](contracts/model-interaction-atlas-model-interaction-1.md).

La propuesta establece que el puerto recibe un `ModelTurnRequest` más configuración de generación y modo de respuesta confiables, y devuelve una `ModelDecision` normalizada con metadatos técnicos. El adaptador traduce formatos y errores del proveedor; el runtime conserva la validación semántica contextual y Atlas mantiene toda identidad, autoridad, política y ejecución.

Se incluyen modos estructurados nativos o structured output, sin fallback de texto libre; taxonomía neutral de errores; tratamiento estricto de truncamiento y respuestas ambiguas; metadatos opcionales; streaming de transporte interno sin decisiones parciales; y perfiles de compatibilidad comprobados por modelo/proveedor exactos.

El puerto textual existente `LLMRequest`/`LLMResponse` permanece como interfaz heredada durante la transición. No se modificó código, no se habilitó tool calling y no se ejecutaron pruebas. La compatibilidad efectiva de Gemma 4 E2B con Ollama no se ha verificado.

**Estado:** contrato propuesto y publicado; pendiente de revisión/aprobación. **Siguiente paso:** revisar la propuesta y luego estudiar el protocolo real de Ollama/Gemma mediante validación local, sin asumir soporte de tool calling.
