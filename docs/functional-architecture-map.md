# F0 — Mapa de composición funcional de Atlas

> Snapshot de composición funcional inicial: 16 de noviembre de 2026. Se añaden actualizaciones incrementales de memoria personal correspondientes a PR #31 (29 de noviembre de 2026). El propietario validó localmente las 15 pruebas focalizadas del almacenamiento; las pruebas nuevas de recuperación contextual siguen pendientes.
> Rama de actualización: `design/verified-agent-delegation-i3-2b`.
> Alcance del mapa F0: snapshot estático inicial. Las actualizaciones de autoridad e identidad se registran en la sección 53; no equivalen a una ejecución local nueva.
> Propósito: seleccionar el primer flujo funcional sin duplicar la base conversacional.

## 1. Punto de entrada y composición actual

### Arranque

- `src/atlas/__main__.py` importa y ejecuta `atlas.cli.main`.
- `pyproject.toml` expone el comando `atlas = atlas.cli:main`.
- `src/atlas/cli.py` es el composition root actual.

### Grafo conversacional verificado

```text
python -m atlas
    |
    v
atlas.cli.main
    |
    +--> SQLiteDatabase
    |       |
    |       +--> SQLiteConversationRepository
    |       +--> ConversationBackup
    |       +--> ConversationExport
    |
    +--> ConversationManager
    +--> ConversationConsoleCommands
    |
    +--> SQLiteDatabase (personal-memory.sqlite3)
    |       |
    |       +--> SQLitePersonalMemoryRepository
    |               |
    |               v
    |        PersonalMemoryManager
    |               |
    |               v
    +--> PersonalMemoryConsoleCommands
    +--> LocalConsoleRequestFactory
    |
    +--> OllamaProvider
    |       |
    |       v
    |   OllamaResponseGenerator
    |       |
    |       v
    |   AssistantService
    |       |
    |       v
    |   ConversationContextProcessor <--- SQLiteConversationRepository
    |       |
    |       v
    |   AtlasCore
    |       |
    |       v
    +--> run_console
```

El modo offline sustituye el generador Ollama por `LocalModeResponseGenerator`. El modo normal usa el modelo configurado por `ATLAS_MODEL` o `gemma4:e2b`, y el endpoint configurado por `ATLAS_OLLAMA_URL` o loopback `127.0.0.1:11434`.

## 2. Responsabilidades existentes que se deben reutilizar

| Componente | Responsabilidad actual | Decisión |
|---|---|---|
| `AtlasCore` | Crea solicitud, delega y valida correlación/contexto | Reutilizar como fachada de entrada |
| `AssistantService` | Genera respuesta conversacional | Mantener separado de capacidades |
| `OllamaResponseGenerator` | Traduce solicitud/contexto a mensajes LLM | No convertirlo en ejecutor de herramientas |
| `ConversationContextProcessor` | Proyecta historial durable acotado y guarda turnos exitosos | Reutilizar para continuidad conversacional |
| `ConversationManager` | Ciclo de vida de conversaciones | Reutilizar |
| `SQLiteConversationRepository` | Persistencia de conversaciones y mensajes | Reutilizar para historial; no mezclar estado de tareas sin diseño |
| `ConversationConsoleCommands` | Comandos de administración de conversaciones y backup/export | Mantener separado de memoria personal |
| `SQLitePersonalMemoryRepository` | Recuerdos personales explícitos en segundo archivo SQLite | Primer incremento en PR #31; no es Memory Engine |
| `PersonalMemoryManager` | Guardar, listar/filtrar y olvidar recuerdos explícitos | Primer incremento en PR #31 |
| `PersonalMemoryConsoleCommands` | `/remember`, `/memories`, `/forget` | Primer incremento en PR #31; sin interpretación LLM |
| `run_console` | Bucle de entrada, streaming y despacho de comandos | Mantenerlo como adaptador de presentación |
| `cli.main` | Composición concreta de dependencias | Añadir aquí los nuevos servicios/adaptadores cuando estén probados |

## 2.1 Memoria personal básica — primer incremento en PR #31

La composición local añade un segundo archivo SQLite, `personal-memory.sqlite3`, separado del historial conversacional. Su migración crea `personal_memory_entries`; el repositorio y manager exponen guardar, listar/filtrar y eliminar. La consola ofrece `/remember`, `/memories` y `/forget ID CONFIRM`. Los recuerdos pertinentes se recuperan por palabras clave y se inyectan como contexto acotado en Ollama; no existe captura automática. El backup cifrado de conversaciones no cubre este archivo.

## 3.1 Planificación funcional aislada (F1)

La rama incorpora un flujo independiente del runtime conversacional:

```text
Proveedor LLM inyectado
        |
        v
OllamaIntentInterpreter
        |
        v
parse_intent_interpretation
        |
        v
AssistantRequestPlanner
        |
        v
AssistantPlanningService
        |
        v
RequestPlanningResult
```

- `atlas.bootstrap.build_request_planner(provider, model)` compone el flujo.
- El proveedor se inyecta; la fábrica no crea conexiones ni inicia servicios.
- La configuración del proveedor para Gemma debe incluir `think=False` y `response_format="json"`, según la prueba manual reportada por el propietario.
- Este flujo todavía no se instancia desde `cli.py`, no recibe solicitudes de la consola y no ejecuta capacidades.

## 3.2 Lectura de workspace y catálogo de capacidades (Ciclo 1 F2)

**Estado: VALIDADO por el propietario; suite completa: 1,157 tests en 9.853 s, todos OK. `python -m compileall -q src tests` también pasó.**

La rama incorpora contratos y adaptadores de lectura independientes del runtime conversacional:

- `LocalWorkspaceAdapter.list_entries(workspace_id)` enumera solo entradas inmediatas y clasifica symlinks sin seguirlos.
- `LocalWorkspaceAdapter.read_file(workspace_id, path)` acepta rutas relativas POSIX normalizadas, rechaza traversal, rutas absolutas y symlinks, exige archivo regular UTF-8 y limita la lectura a 1 MiB por defecto.
- `WorkspaceFileReadingService` valida el tipo y el binding exacto de workspace/ruta del resultado.
- `CapabilityCatalog` contiene exclusivamente `workspace.list` y `workspace.read`, ambas `READ_ONLY`; `validate_intent` comprueba parámetros exactos. El catálogo no contiene handlers ni concede autorización.
- Estas capacidades aún no están conectadas a `cli.py`, a la consola ni al runtime. La lectura tampoco sustituye CAM ni el gate de ejecución.

### Servicio de aplicación workspace.list (F2.2)

El caso de uso se mantiene separado del adaptador:

```text
Solicitud de aplicación
        |
        v
WorkspaceListingService
        |
        v
WorkspaceReader (puerto)
        |
        v
LocalWorkspaceAdapter
        |
        v
WorkspaceListing
```

- El servicio recibe un lector inyectado; no recibe rutas del modelo ni conoce el sistema de archivos.
- Valida que `workspace_id` sea texto no vacío.
- Comprueba que el adaptador devuelva `WorkspaceListing` y que el ID del resultado coincida con el solicitado.
- Propaga errores de dominio, como `NotFoundError`, sin transformarlos en éxitos.
- Incluye prueba de integración unitaria del servicio con el adaptador local y fixtures temporales.
- No se integra todavía en `bootstrap.py`, `cli.py` ni el runtime conversacional.

## 3.3 Escritura controlada de workspace (Ciclo 2 F2)

**Estado: VALIDADO por el propietario; suite completa: 1,182 tests en 9.769 s, todos OK.**

- `LocalWorkspaceWriteAdapter` mantiene payload y manifest bajo `.atlas-staging`, reservado y oculto a los servicios de lectura.
- `stage_write` no modifica el destino. Exige un `operation_id` UUID, contenido UTF-8 limitado a 1 MiB y `expected_sha256` para actualizaciones.
- `commit_write` verifica que el destino conserve el hash esperado, registra `COMMITTING` antes del efecto y usa link exclusivo para crear o replace atómico para actualizar; sincroniza el directorio antes de registrar `COMMITTED`.
- `assess_recovery` es una inspección de solo lectura: distingue staging listo, commit confirmado tras crash, commit no aplicado, conflicto y corrupción. No decide ni ejecuta una recuperación automática.
- `WorkspaceFileWritingService` valida bindings de workspace/operación y solo devuelve éxito si el adaptador confirma el commit.
- El protocolo serializa escritores cooperativos de Atlas mediante locks locales por destino y usa SHA-256 para detectar cambios previos. No coordina escritores externos ni ofrece atomicidad con SQLite.
- La escritura no se añadió a `IntentKind` ni a `CapabilityCatalog`, y no se conectó a CLI/runtime. No es una autorización CAM ni un gate de ejecución.

## 3.4 Gate CAM de ejecución read-only (Ciclo 3.1)

**Estado: VALIDADO por el propietario; suite completa: 1,194 tests en 9.318 s, todos OK.**

- `WorkspaceCapabilityExecutionService` valida un plan de un solo paso y exige confirmación explícita de revisión.
- Revalida la identidad contra el par canónico UserId/Identity de `SQLiteLocalAuthorityUnitOfWork`; exige proyecto y entorno activos; consulta Grants del propietario canónico y evalúa el recurso/acción exactos con `AuthorizationEvaluator`.
- `workspace.list` usa `resource_type=workspace` y el ID exacto del workspace. `workspace.read` usa `resource_type=workspace_file` y un ID JSON canónico que liga workspace y ruta.
- La operación de filesystem ocurre dentro de la misma UoW `BEGIN IMMEDIATE` que leyó las autoridades. `get_environment()` fue corregido para usar la conexión transaccional recibida.
- Este es un gate local read-only, no un coordinador genérico ni una verificación criptográfica de evidencia. No está conectado a CLI/runtime y no autoriza escritura. La política de prueba asigna los workspaces al UserId canónico de la sesión.

## 4. Límites observados

- `AtlasCore` solo expone `respond` y `respond_streaming`; no tiene un caso de uso de planificación ni ejecución.
- `AssistantService` solo genera texto informativo.
- `ATLAS_SYSTEM_PROMPT` indica que el modelo no tiene herramientas y no puede afirmar que ejecutó operaciones.
- El historial de conversación es durable; el estado de tareas aún no está implementado como flujo de usuario.
- `run_console` despacha comandos que empiezan por `/` al handler, y el resto del texto se envía al runtime conversacional.
- Los contratos P3-SR están bajo `tests/evaluation/phase3`; no son herramientas productivas y no deben conectarse al runtime.
- Los módulos de Identity/CAM y Memory Engine no deben considerarse servicios operativos del Assistant por el mero hecho de existir en el repositorio.

## 5. Primer flujo vertical seleccionado

Construir un workspace de prueba dedicado y un flujo de proyecto mínimo, antes de generalizar a agentes, skills o Scheduler.

### Caso de uso inicial

El propietario solicita: "Inspecciona el workspace demo y dime qué archivos contiene".

Flujo previsto:

1. La capa de aplicación reconoce una intención soportada: `workspace.list`.
2. La aplicación valida los parámetros requeridos y el workspace seleccionado.
3. Atlas presenta un plan pequeño y explícito.
4. El usuario confirma la ejecución del flujo de prueba.
5. Un adaptador local enumera archivos únicamente dentro del workspace demo configurado.
6. El adaptador devuelve un resultado estructurado con rutas relativas, tamaños y estado.
7. Atlas presenta el resultado real; si ocurre un error, lo informa sin inventar éxito.
8. La conversación conserva la solicitud y la respuesta; el estado de tarea se persistirá en su propio repositorio en el incremento siguiente.

### Por qué empezar con listado

- Es una operación real, observable y fácil de verificar.
- No requiere modificar archivos.
- Valida el recorrido intención → plan → capacidad → resultado.
- Permite introducir el catálogo de capacidades y el contrato de ejecución sin construir aún un sistema general de herramientas.
- El workspace de prueba puede crearse con datos de fixture y mantenerse fuera de los datos personales.

`workspace.read` ya dispone ahora de un adaptador de lectura UTF-8 limitado a rutas relativas, un servicio de aplicación y pruebas de confinamiento. Las operaciones de escritura se incorporarán después de integrar la frontera de autorización/consistencia y demostrar el flujo de lectura.

## 6. Diseño funcional incremental

### F1 — Interpretación y planificación

Introducir en la capa de aplicación, sin alterar el generador conversacional existente:

- Un catálogo cerrado de intenciones soportadas.
- Un contrato inmutable de intención y parámetros.
- Un resultado de interpretación que pueda pedir aclaraciones o declarar intención no soportada.
- Un plan con pasos tipados, capacidad requerida y resultado esperado.
- Un adaptador de interpretación LLM intercambiable; la validación de aplicación conserva la autoridad sobre el esquema y las capacidades disponibles.

No depender de coincidencias de texto aisladas como clasificador definitivo. El modelo puede proponer una intención, pero la aplicación valida que exista y que sus parámetros cumplan el contrato.

### F2 — Capacidades de workspace

Empezar con:

1. `workspace.list`
2. `workspace.read`
3. `workspace.write` sobre archivos de prueba explícitos, después de validar las dos primeras.

La raíz del workspace se configura en la composición local. Las operaciones reciben rutas relativas y devuelven resultados estructurados. El adaptador no se expone al modelo como acceso general al sistema de archivos.

### F3 — Ejecución y estado

Añadir un modelo de tarea con ID, estado, plan, timestamps y resultado/error; repositorio SQLite separado o tablas dedicadas y migración versionada; servicio de aplicación que ejecuta pasos secuenciales y registra estados. No duplicar el historial conversacional dentro del registro de tarea.

### F4 — Continuidad

Asociar tarea y conversación mediante identificadores. Al iniciar, recuperar tareas no terminales y mostrar su estado; no reejecutar automáticamente operaciones cuyo resultado sea incierto. Para la primera versión, la continuidad puede permitir consultar y reanudar manualmente una tarea de prueba.

### F5 — Experiencia integrada

Añadir comandos de consola como `/capabilities`, `/tasks` y `/task <id>`, más un flujo conversacional de plan/confirmación/resultado. Mantener la administración de conversaciones existente sin cambios regresivos.

## 7. Pruebas mínimas por incremento

- Unitarias: validación de intención, parámetros, plan, transiciones de tarea y resultado del adaptador.
- Integración: repositorio SQLite de tareas con base temporal.
- Workspace: listado y lectura sobre fixtures; ruta inexistente y workspace vacío.
- Consola: plan, confirmación, resultado y error observable.
- Regresión: ejecutar la suite completa vigente y registrar el total validado por el propietario.

No se marcará F1–F5 como completada hasta ejecutar las pruebas en el entorno local del propietario y comprobar el flujo vertical real.

## 8. Estado F0

**Inspección estática realizada:** composition root, fachada AtlasCore, AssistantService, generador Ollama, proyección de contexto, gestor de conversaciones y consola.

**Pendiente para cerrar F0 con evidencia local:** comprobar que el checkout Debian está en el mismo commit/branch y ejecutar la suite de regresión antes de introducir cambios de código.

**Estado actual:** F1.1–F1.5 están implementadas y el propietario validó Gemma real más 886/886 pruebas. F2.1 añade el contrato y adaptador local `workspace.list`; la validación local está pendiente. Ninguna de estas capacidades está conectada todavía a `cli.py` ni al runtime conversacional.


## 9. Frontera de autorización y revisión (F2.3)

Documento de diseño: [F2.3 — Frontera de autorización, revisión y ejecución](design/assistant-workspace-execution-boundary.md).

La inspección de los contratos existentes identificó que:

- `AuthorizationEvaluator` evalúa Grants y produce `AuthorizationEvaluation`, que es interno y no constituye autorización pública.
- `AuthorizationPort` devuelve `AuthorizationResult`, cuyo `ALLOW` exige un `AuthorizationSnapshot` específico de Memory.
- `MemoryAuthorizationService` no es un autorizador de operaciones workspace.
- No existe un Approval Manager general conectado al flujo funcional.
- `OperationContext` permite proyecto y entorno ausentes; una operación protegida debe resolverlos confiablemente y fallar cerrado si son obligatorios.

Por tanto, la composición futura debe separar revisión de intención, autorización CAM y aprobación humana. La confirmación de revisión no concede permisos; una aprobación no convierte DENY en ALLOW; la autorización se revalida antes de ejecutar. El siguiente incremento diseñará el contrato genérico de evidencia CAM sin conectar aún consola ni runtime.

**Estado:** F2.1 validada (893 pruebas en ese punto); F2.2 validada por el propietario con 900/900 pruebas; F2.3 diseño documentado, sin implementación de autorización, aprobación o ejecución.


## 10. Contrato de autorización de operaciones (F2.3.1)

Se añadieron contratos separados del resultado de autorización de Memory:

- `atlas.authorization.operation_models.OperationAuthorizationEvidence`: claims ligados al request, actor/revisión, proyecto, entorno, acción, recurso/owner exactos, Grant/revisión y vigencia.
- `OperationAuthorizationEvidence.matches(request)` valida correspondencia de claims; `is_current_at(now)` valida solo la ventana temporal.
- `OperationAuthorizationResult`: exige evidencia para ALLOW y la prohíbe para DENY/REQUIRE_APPROVAL.
- `atlas.ports.operation_authorization.OperationAuthorizationPort`: puerto de evaluación sin ejecución.
- Pruebas en `tests/unit/test_operation_authorization_contracts.py`.

Estos modelos no autentican al issuer, no prueban revocación actual ni sustituyen un servicio CAM confiable. No existe todavía adaptador productivo ni integración al Assistant/CLI. La validación local de este incremento está pendiente.


## 11. Verificación de evidencia de operación (F2.3.2)

- Puerto `OperationAuthorizationEvidenceVerifierPort`: contrato para validar emisor y decisión CAM, estado/revisión de identidad, Grant, proyecto y entorno.
- Servicio `OperationAuthorizationEvidenceVerificationService`: valida coincidencia exacta y vigencia temporal local; delega la comprobación autoritativa al puerto.
- Estados `VERIFIED`, `DENIED`, `UNAVAILABLE`; cualquier excepción del verificador falla cerrado.
- Pruebas en `tests/unit/test_operation_authorization_verification.py`.

No existe adaptador concreto. El resultado VERIFIED no ejecuta ni concede por sí solo una capacidad. Para operaciones con efectos se necesita una garantía contra carreras de revocación, no una lectura puntual eventual. Validación local pendiente.


## 12. Binding completo de revisiones de autoridad (F2.3.3a)

`OperationAuthorizationEvidence` ahora exige cuatro revisiones positivas: actor, Grant, proyecto y entorno. El verificador confiable deberá contrastarlas con las fuentes canónicas. Se añadieron pruebas para rechazar cero, negativos y booleanos en project_revision/environment_revision.

Este cambio solo completa los claims; no verifica por sí mismo que las revisiones sigan actuales ni cierra carreras de concurrencia. Validación local pendiente.


## 13. Hallazgo F2.3.3b — No hay aún coordinador autoritativo común

La inspección confirma:
- `RevisionValidationPort` es específico de Memory y de `AuthorizationSnapshot`; requiere invalidation-first y comparación de `ConsistencyPosition` dentro de la UoW.
- `GrantRepository` no ofrece coordinación de invalidación.
- `SQLiteIdentityAuthority` aplica CAS a identidad, no coordina cambios de autoridad.
- `AuthorityChangeCoordinatorPort` no tiene adaptador concreto encontrado en esta rama.
- `SQLiteAuthorityChangeStore` solo almacena reservas/idempotencia, no realiza fencing ni reconciliación.

No se debe construir un verificador genérico con lecturas puntuales ni simular consistencia global. El verificador de operaciones sigue siendo un puerto sin adaptador. La implementación de ejecución queda bloqueada hasta que exista una autoridad de consistencia compartida o se apruebe explícitamente un perfil local de prueba sin efectos que no afirme garantías de revocación concurrente.


## 14. F2.3.4 — Decisión sobre consistencia de operaciones

Documento: [Frontera de consistencia para operaciones del Assistant](design/assistant-operation-consistency-boundary.md).

La evidencia CAM, incluso verificada, no es admisión ni permiso de ejecución. Las operaciones requieren una admisión exacta y coordinada con invalidación/fencing. La serialización `BEGIN IMMEDIATE` solo es una garantía válida si todas las fuentes de autoridad, el journal y las admisiones participan en la misma SQLiteDatabase/UoW y cada mutación usa el mismo coordinador.

El primer perfil posible es de solo lectura (`workspace.list`, `workspace.read`). Las escrituras quedan fuera hasta tener un protocolo durable que cubra staging, commit del filesystem y recuperación de resultados inciertos. No se ha creado adaptador ni conectado runtime.

**Siguiente inspección:** matriz de Identity/Grant/Project/Environment → repositorio → base de datos → UoW → caminos de mutación.


## 15. F2.3.5 — Inventario de persistencia CAM

El inventario detallado está en [assistant-operation-consistency-boundary.md](design/assistant-operation-consistency-boundary.md). Hallazgos:

- Identity: `compose_sqlite_identity(path)` crea su propia instancia SQLite; CAS directo de estado, sin invalidación común.
- Grant: solo Protocol y UoW para Grant/renovaciones; no se encontró adaptador SQLite concreto. `issue` escribe directo; revoke depende de un coordinador inyectado no implementado.
- Project/Environment: contratos de metadatos de Memory sin repositorios canónicos de producto encontrados.
- Journal/authority changes: persistencia SQLite separada; no está compuesta con las cuatro autoridades.

No existe UoW compartida ni coordinador concreto. El adaptador de verificación no debe implementarse hasta decidir si se construyen las fuentes canónicas locales y se migran sus mutaciones, o si CAM se aplaza para el perfil de lectura inicial.

## 16. F2.3.6 — Composición Identity sobre base compartida

Se añadió `compose_sqlite_identity_on_database(database)` como seam de composición. Permite que una futura raíz de autoridad local cree una única `SQLiteDatabase` y entregue la misma instancia a Identity. La composición standalone por ruta se mantiene compatible.

Pruebas para reutilización exacta de la instancia y rechazo de tipos inválidos. Pendiente de ejecución local. No implica aún autoridad común ni cambia el runtime.

## 17. F2.3.7 — Persistencia canónica inicial de Grants

Migración SQLite v7 y adaptador `SQLiteGrantRepository`. Grants se almacenan como una unidad de revisión: IDs/scope/acciones inmutables, CAS por revisión, revocación terminal y retención de tombstones. `SQLiteLocalAuthorityFoundation` compone Identity, Grants y el ledger de cambios sobre la misma instancia SQLite.

Validado por el propietario con 943/943 pruebas. Pendiente: fuentes canónicas Project/Environment (en desarrollo), coordinador durable de invalidación/fencing. Sin runtime.

## 18. F2.3.8 — UoW transaccional de Grant + renovaciones

Migración v8 y `SQLiteGrantRenewalRepository`. `SQLiteAuthorizationUnitOfWorkFactory` une repositorios de Grant y renovación en una misma transacción SQLite inmediata; la confirmación es explícita y solo se materializa al salir sin excepción. Se conectan `GrantRenewalService` y el modo configurado de `GrantManagementService.issue` a esta abstracción. El repositorio de renovaciones conserva binding inmutable, CAS de versión, decisión terminal e historial no borrable.

Validado por el propietario con 957/957 pruebas. Pendiente: obligar todo el wiring de emisión a usar la fábrica, incorporar todas las mutaciones al coordinador común, invalidación/fencing y admisión.

## 19. F2.3.9 — Fuentes canónicas Project y Environment

Migración v9: tablas `atlas_projects` y `atlas_environments` con identificador inmutable, estado, revisión CAS y retención de tombstones. `SQLiteProjectEnvironmentRepository` implementa los dos puertos de metadatos existentes y se añade a `SQLiteLocalAuthorityFoundation` usando la misma instancia SQLite compartida con Identity, Grants, renovaciones y authority-change ledger.

Validado por el propietario con 967/967 pruebas. Las mutaciones de Project/Environment aún no están coordinadas por invalidación/fencing y no deben utilizarse como prueba de admisión segura.

## 20. F2.3.10 — Auditoría de mutaciones

La auditoría confirma que la persistencia compartida no equivale a consistencia de autoridad: Identity, emisión y renovación de Grant, y cambios Project/Environment aún tienen rutas sin coordinador de invalidación/fencing. La revocación exige un coordinador por contrato, pero no hay implementación concreta completa. El ledger SQLite es solo reserva/idempotencia. Se documentó el orden para cerrar todos los caminos de mutación antes de admisión. Sin cambios runtime; F2.3 permanece sin integración.

## 21. F2.3.11 — Emisión de Grant fail-closed

`GrantManagementService.issue` exige ahora `unit_of_work_factory` y rechaza emitir si falta, eliminando su fallback de escritura directa. La unicidad y creación siguen dentro de una UoW. Prueba nueva cubre ausencia de UoW. Validado por el propietario con 968/968 pruebas; no equivale a coordinación de invalidación/fencing.

## 22. F2.3.12 — Auditoría de renovaciones

La aprobación de renovación actualiza Grant + solicitud atómicamente en UoW, pero no hace fencing/invalidation de admisiones antiguas. Solicitud, aprobación y rechazo requieren semánticas diferenciadas; aprobación humana del propietario no reemplaza CAM. La futura operación debe vincular revisión Grant y versión de renovación, actor/owner/project/environment y pasar por coordinación durable. Sin cambios runtime.

## 23. F2.3.13 — Cambios multiobjetivo

Diseño publicado para operaciones que modifican varias autoridades. Aprobación de renovación requiere objetivos tipados para Grant y solicitud, una reserva/idempotencia común, CAM vinculado a todos los objetivos, fencing conjunto, CAS atómico y reconciliación completa. El contrato y el store actuales de una autoridad no se han cambiado. Diseño solamente; sin runtime ni pruebas.

## 24. F2.3.14 — Modelos multiobjetivo

Contratos inmutables añadidos para cambios que afectan varias autoridades: targets tipados (incl. Grant y Grant renewal), revisión +1, orden canónico, no duplicados, contexto de actor/owner/action e idempotencia. Pruebas de contrato añadidas. Publicado, pendiente de validación local; sin store/coordinador/runtime.

## 25. F2.3.15 — Persistencia multiobjetivo

SQLite schema v10 incorpora tablas separadas para operaciones multiobjetivo, idempotencia y targets. El store persiste operación + conjunto completo + clave idempotente en una UoW; replays exactos recuperan la reserva, conflictos semánticos se rechazan y triggers sellan los targets. El ledger de una autoridad permanece intacto. Validado por el propietario con 988/988 pruebas. En ese punto no había claims exclusivos, CAM, fencing, invalidación ni coordinación de fuentes.

## 26. F2.3.16 — Claims exclusivos multiobjetivo

Migración v11 y `SQLiteAuthorityChangeStore.acquire_multi_claims` proporcionan exclusión local por recurso: cada `(authority_kind, authority_id)` solo puede pertenecer a una operación multiobjetivo. El conjunto se adquiere completo bajo `BEGIN IMMEDIATE`; reintentos exactos son idempotentes y conflictos no dejan claims parciales. Los claims quedan ligados a targets de operaciones `REQUESTED` y SQL impide su modificación/eliminación.

No existe todavía liberación: sin recibo durable de reconciliación terminal, liberar por estado sería inseguro. Los claims permanecen retenidos hasta un futuro protocolo coordinado de liberación. Sin CAM, fencing, invalidación, escritura de fuentes ni runtime. Validado por el propietario con 993/993 pruebas.

## 27. F2.3.17 — Contrato de evidencia terminal

Se añadieron `AuthorityChangeTerminalOutcome`, `AuthorityChangeTerminalTarget` y `AuthorityChangeTerminalEvidence`. El recibo vincula operation_id, referencia durable, registrador, timestamp UTC y cada target reservado. COMPLETED requiere observación de todas las revisiones propuestas; ABORTED requiere que todas sigan en sus revisiones esperadas. La coincidencia contra la reserva comprueba operación, tipo/ID y revisiones exactas.

Este es un contrato estructural, no un verificador de autenticidad: no demuestra que la reconciliación ocurrió ni autoriza liberar claims. No existe aún persistencia del recibo, transición terminal atómica ni liberación. Validado por el propietario con 1003/1003 pruebas. Runtime desconectado.



## 28. F2.3.18 — Persistencia atómica de recibo terminal

Migración v12 y SQLiteAuthorityChangeStore.record_multi_terminal_evidence persisten recibo, conjunto observado de objetivos y transición terminal dentro de una misma UoW. Solo acepta operaciones RECONCILING con todos sus claims y un recibo que coincida exactamente con la reserva. Replays exactos recuperan el recibo original; recibos distintos se rechazan. La recuperación recalcula digest y canonicalización para detectar corrupción del recibo persistido. Triggers y FKs sellan la evidencia, exigen objetivos completos antes del estado terminal y hacen final el estado COMPLETED/ABORTED.

Los claims continuaban retenidos en F2.3.18. El digest no autentica la referencia externa ni demuestra su veracidad. Validado por el propietario con 1014/1014 pruebas.


## 29. F2.3.19 — Liberación auditable de claims

Migración v13 añade un ledger inmutable de liberaciones. El trigger SQL solo permite borrar claims cuando existe un recibo de liberación ligado al digest terminal y la operación está COMPLETED/ABORTED con conjuntos completos de targets, observaciones y claims. `release_multi_claims` vuelve a verificar el recibo y el binding exacto; inserta el recibo de liberación y elimina todos los claims en una UoW. Reintentos exactos son idempotentes, los estados no terminales conservan claims y los casos inconsistentes fallan cerrados.

El historial de liberación se conserva y los recursos quedan disponibles para nuevas operaciones tras el commit. El digest no autentica la referencia externa ni prueba su veracidad. No implementa CAM, fencing, invalidación ni coordinador de fuentes; runtime desconectado. Validado por el propietario con 1021/1021 pruebas.


## 30. F2.3.20 — Auditoría de recuperación de claims

Se incorpora `MultiAuthorityClaimAudit` y `SQLiteAuthorityChangeStore.audit_multi_claims`, API de solo lectura que contrasta estado de operación, targets reservados, claims activos, evidencia terminal reconstruida y ledger de liberación. Clasifica estados sanos como UNCLAIMED, CLAIMED, TERMINAL_CLAIMS_HELD y RELEASED; clasifica cualquier contradicción, corrupción de digest o conjunto parcial como INCONSISTENT. No modifica ni repara datos y no libera claims. Operación desconocida devuelve None.

No autentica evidencia externa ni demuestra reconciliación real. Sin CAM, fencing, invalidación o coordinador de fuentes; runtime desconectado. Validado por el propietario con 1030/1030 pruebas (16 de noviembre de 2026).


## 31. F2.3.21 — UoW compartida de autoridades canónicas

Se incorpora `SQLiteLocalAuthorityUnitOfWork`, una composición sobre una sola transacción SQLite para Identity, Grants, renovaciones, Project y Environment. Identity y Project/Environment aceptan una UoW externa, sin abrir transacciones anidadas. Las pruebas cubren atomicidad entre repositorios, rollback por excepción, propiedad de la base y ciclo de vida de la UoW.

No incluye atomicidad con el ledger de operaciones/claims. No es coordinador CAM ni habilita runtime. Validado por el propietario con 1040/1040 pruebas.


## 32. F2.3.22 — Ledger de operaciones integrado en UoW compartida

`SQLiteAuthorityChangeStore` acepta una `SQLiteUnitOfWork` externa y dirige tanto sus lecturas como sus escrituras por la conexión activa. La composición `SQLiteLocalAuthorityUnitOfWork` expone ahora Identity, Grants, renovaciones, Project, Environment y el ledger de operaciones/claims sobre una única transacción SQLite.

Se cubre commit y rollback conjuntos de cambios canónicos y reserva de operación, además del uso posterior al cierre. La atomicidad se limita a persistencia SQLite. No define política de coordinación, autorización CAM, admisión, invalidación, fencing ni reconciliación externa. Runtime desconectado. Validado por el propietario con 1043/1043 pruebas (16 de noviembre de 2026).


## 33. F2.3.23 — Ciclo de vida multiobjetivo

La migración v14 y `transition_multi_status` imponen una máquina de estados forward-only con compare-and-set y claims completos en cada avance. SQLite protege también las transiciones directas que evadan el repositorio. COMPLETED/ABORTED continúan protegidos por la evidencia terminal durable. Los estados intermedios son marcadores de flujo, no pruebas de efectos externos ni autorización. BLOCKED/recovery y runtime siguen desconectados.

**Estado:** VALIDADA localmente por el propietario; suite completa: 1048 tests en 9.026 s, todos OK.


### 34. Diagnóstico de recuperación multiobjetivo

El método `SQLiteAuthorityChangeStore.assess_multi_recovery` combina el estado del ledger con `audit_multi_claims` y devuelve una clasificación de solo lectura. Los estados intermedios ambiguos permanecen explícitamente desconocidos; no se interpretan como permiso para reintentar. La evaluación no altera el ledger ni los claims.

**Estado: F2.3.24 VALIDADA.** Suite completa: 1054 tests OK.


## 35. F2.3.25 — Contrato de decisión de recuperación

recommend_multi_recovery_decision convierte una evaluación de recuperación en una recomendación declarativa vinculada al operation_id. El resultado incluye tipo de decisión, código de motivo y requisitos de evidencia independiente. Se separan explícitamente la revalidación de autoridad, la verificación de invalidación, la verificación del efecto en la fuente, la reconciliación, la revisión terminal y la intervención humana.

La decisión expone automatic_action_permitted = False para todas las disposiciones. No ofrece acciones de retry, no cambia estado, no libera claims y no autentica evidencia. La implementación permanece fuera del runtime.

**Estado: VALIDADA.** Suite completa: 1061 tests en 7.206 s, todos OK.


## 36. F2.3.26 — Evidencia independiente y verificación

Nuevos contratos en memory, ports y application modelan evidencia de recuperación no confiable y delegan su autenticidad a un verificador explícitamente confiable. Se exige coincidencia exacta de operation_id, tipo de evidencia, todos los objetivos y sus revisiones; la ventana temporal debe estar vigente. Digest y referencia de atestación son datos declarativos, no prueba de autenticidad.

El servicio falla cerrado: DENIED para evidencia inválida o no coincidente, UNAVAILABLE ante fallo del verificador y VERIFIED solo ante retorno exacto True. No habilita acciones ni altera el ledger. La implementación concreta de criptografía y adaptadores de fuentes autoritativas queda pendiente.

**Estado: VALIDADA.** Suite completa: 1072 tests en 7.828 s, todos OK.


## 37. Política de confianza de emisores de evidencia

`atlas.authorization.recovery_evidence_trust.RecoveryEvidenceIssuerTrustPolicy` contiene el alcance permitido por emisor y su ventana de vigencia. El puerto `RecoveryEvidenceIssuerTrustPolicyPort` resuelve la política actual. La capa application aplica esta política antes de llamar al verificador independiente. La política y el verificador son controles separados: la primera limita quién puede declarar qué; el segundo autentica la atestación y valida el contenido y las fuentes.

No hay todavía un adaptador de almacenamiento de políticas ni una implementación criptográfica concreta. El flujo permanece desconectado del runtime.

## 38. Persistencia SQLite de políticas de confianza

La migración v15 conserva snapshots append-only de políticas de confianza de emisores de evidencia. `SQLiteRecoveryEvidenceIssuerTrustPolicyRepository` implementa `RecoveryEvidenceIssuerTrustPolicyPort`, ofrece lectura de la política vigente e historial por emisor, y exige CAS para anexar la revisión siguiente. La UoW local compartida expone el repositorio para cambios atómicos con las demás autoridades persistidas.

El repositorio no valida firmas ni claves y no concede autoridad de recuperación. El servicio de verificación continúa dependiendo del puerto; no se añade integración al runtime.

**Estado: VALIDADO.** El propietario confirmó 1088/1088 pruebas correctas.


## 39. Auditoría de integridad de políticas de confianza

Se añadieron `RecoveryEvidenceIssuerTrustPolicyAuditStatus`, `RecoveryEvidenceIssuerTrustPolicyAudit` y `RecoveryEvidenceIssuerTrustPolicyAuditReport`, además de `audit_issuer()` y `audit_all()` en el repositorio SQLite. Los diagnósticos distinguen `HEALTHY`, `DISABLED`, `CORRUPT` y `MISSING_POLICY`; detectan saltos de revisión, registros no canónicos y contenido inválido. La auditoría es de solo lectura y no modifica ni repara el estado.

`audit_all()` usa una única consulta ordenada para obtener un snapshot coherente. Sin un registro independiente de emisores esperados, no puede descubrir emisores que nunca se registraron; para ese caso se consulta `audit_issuer(issuer_id)`. **Estado: VALIDADO.** Suite completa: 1094 tests OK.

## 40. Inventario autoritativo de emisores de evidencia

Se añade el contrato `RecoveryEvidenceIssuerRegistration`, su puerto de lectura y el adaptador SQLite `SQLiteRecoveryEvidenceIssuerRegistryRepository`. La migración v16 conserva snapshots append-only, con revisiones consecutivas y prohibición SQL de UPDATE/DELETE. Los cambios de estado requieren append con `expected_revision`.

La UoW local compartida expone `recovery_evidence_issuer_registry`. `audit_inventory()` cruza los emisores registrados con las políticas de confianza desde un único snapshot y detecta emisores esperados sin política, políticas huérfanas, estados deshabilitados y corrupción de historial. Es diagnóstico de solo lectura; no autentica emisores ni autoriza evidencia.

**Estado: VALIDADO por el propietario; suite completa: 1106 tests en 9.086 s, todos OK.**

## 41. F2.3.31 — Gate del inventario en el servicio verificador

`MultiAuthorityRecoveryEvidenceVerificationService` ahora exige el puerto del inventario además del puerto de políticas y del verificador independiente. La evidencia debe pasar primero el binding y la ventana temporal; después, el servicio consulta el registro vigente del emisor. Ausencia, deshabilitación o discrepancia de issuer_id producen DENIED sin consultar política ni verificador. Una excepción del inventario produce UNAVAILABLE y falla cerrado.

Solo después se consulta la política vigente y, si esta permite la evidencia, se invoca el verificador independiente. Registro, política y autenticidad criptográfica son controles separados.

**Límite de concurrencia:** la lectura previa del inventario no prueba que el emisor siga habilitado en el instante de un efecto posterior. La garantía frente a desactivaciones concurrentes requiere coordinación de admisión/fencing y verificación en el punto de efecto. Esta fase no autoriza recuperación ni conecta el runtime. **Estado: VALIDADO por el propietario; suite completa: 1110 tests en 8.196 s, todos OK.**
## 42. F2.3.32 — Revalidación de revisión del emisor

La verificación queda ligada a la revisión inicial del inventario. Tras el retorno positivo del verificador, se vuelve a leer el registro; el servicio solo devuelve VERIFIED si el emisor continúa habilitado y la revisión no cambió. El resultado incluye `issuer_registry_revision`. Un cambio durante la verificación produce DENIED y una segunda lectura no disponible produce UNAVAILABLE.

Esta comprobación detecta cambios concurrentes durante el cálculo criptográfico, pero no es un fence consumible ni protege la ventana posterior al retorno. La admisión y el efecto real aún necesitarán coordinación transaccional/fencing en su propio punto de efecto. No se habilita runtime ni recuperación.

**Estado: VALIDADO por el propietario; suite completa: 1131 tests en 10.314 s, todos OK.**


## 43. F2.3.33 — Contrato de admisión transaccional

La capa application construye `RecoveryEvidenceAdmissionCommand` únicamente desde `RecoveryEvidenceVerificationStatus.VERIFIED`, preservando el binding de evidencia y revisión de emisor. El puerto `RecoveryEvidenceAdmissionPort` exige atomicidad para validar inventario vigente, operación/targets/claims y consumo único de evidencia, y define resultados diferenciados para replay exacto, revisión obsoleta, emisor deshabilitado, discrepancia, reutilización e indisponibilidad.

Actualmente solo existen el contrato y sus pruebas. No hay adaptador persistente ni admisión efectiva; el contrato tampoco es autoridad para un efecto. La futura implementación deberá integrar el ledger y el inventario en la misma UoW y, posteriormente, coordinar el efecto bajo esa frontera.

**Estado: VALIDADO por el propietario; suite completa: 1131 tests en 10.314 s, todos OK.**

## 44. F2.3.34 — Adaptador SQLite de admisión

La composición `SQLiteLocalAuthorityUnitOfWork` expone `recovery_evidence_admissions`, un adaptador que comparte la conexión transaccional con el registro de emisores y el ledger multiobjetivo. La migración v17 conserva recibos inmutables y evita duplicar evidence_id. El adaptador comprueba revisión actual/habilitada, estado no terminal admitido, objetivos y claims completos antes de insertar el binding canónico.

La serialización `BEGIN IMMEDIATE` cierra la carrera entre la consulta de revisión y la inserción de admisión dentro de SQLite. No cierra la ventana entre la admisión y un efecto externo posterior: ese futuro efecto tendrá que compartir una frontera de coordinación/fencing propia. `ADMITTED` solo significa que el recibo quedó registrado.

**Estado: VALIDADO por el propietario; suite completa: 1129 tests en 8.515 s, todos OK.**

El resultado VERIFIED conserva el digest canónico SHA-256 de la evidencia completa. La fábrica de admisión compara el contenido exacto y el recibo persistido conserva ese digest junto con el comando canónico.

## 45. F2.3.35 — Auditoría de integridad de admisiones

`SQLiteRecoveryEvidenceAdmissionRepository` añade `audit_admission()` y `audit_all()` como consultas de solo lectura. La auditoría valida canonicalización y SHA-256 del comando, consistencia entre columnas y payload, estructura y orden de objetivos, existencia histórica de la revisión del emisor, correspondencia con los targets inmutables de la operación y timestamps UTC canónicos. Devuelve `HEALTHY` o `CORRUPT` con códigos diagnósticos; no repara registros ni vuelve a autenticar evidencia externa.

**Límite:** la integridad histórica del recibo no demuestra autoridad vigente ni concede permiso para efectos o recuperación.

**Estado: VALIDADO por el propietario; suite completa: 1131 tests en 10.314 s, todos OK.**

## 46. F2.3.36 — Concurrencia de admisiones

Se incorporan pruebas concurrentes con dos instancias independientes de `SQLiteDatabase` sobre el mismo archivo. La competencia admisión/desactivación debe resolverse como uno de dos órdenes seriales válidos: recibo ligado a la revisión habilitada antes de la desactivación, o rechazo por revisión obsoleta tras la desactivación. La competencia entre dos admisiones exactas debe producir exactamente un ADMITTED y un REPLAYED, con una única fila persistida.

Las pruebas no amplían el comportamiento de producción: validan el bloqueo transaccional `BEGIN IMMEDIATE` ya existente. No demuestran fencing de efectos externos, coordinación distribuida ni habilitan recuperación/runtime.

**Estado: VALIDADO por el propietario; suite completa: 1133 tests en 9.225 s, todos OK.**

## 47. F2.3.37 — Auditoría temporal del inventario del emisor

La auditoría de recibos ahora valida el estado histórico del emisor en `recorded_at`: la revisión referenciada debe existir y estar habilitada, su fecha `changed_at` no puede ser posterior al recibo y no debe existir una revisión superior efectiva en ese mismo instante. Una revisión posterior efectiva después del recibo no corrompe el registro histórico.

Se incorporan pruebas para ambos lados de esa frontera temporal: una desactivación posterior legítima mantiene HEALTHY; una revisión superior retrodatada produce CORRUPT con `ISSUER_REVISION_NOT_LATEST_AT_ADMISSION`.

La comprobación es de solo lectura y depende de timestamps almacenados localmente; no autentica el reloj ni la procedencia externa de los cambios. No habilita acciones, efectos ni runtime.

**Estado: VALIDADO por el propietario; suite completa: 1135 tests en 9.444 s, todos OK.**

## 48. F2.3.38 — Auditoría global de admisiones

La auditoría de admisiones cruza ahora los recibos con las operaciones y sus reservas. Detecta operación inexistente, revisión histórica del emisor ausente, duplicidad de evidence_id y discrepancias en el conjunto de claims. Para operaciones terminales, reconoce que los claims pueden haberse liberado, pero exige el recibo de liberación y la coincidencia exacta de los objetivos terminales.

El informe añade `global_diagnostic_codes` e `is_healthy` sin reemplazar el detalle por recibo. Una prueba de corrupción controlada demuestra la detección de un claim faltante.

La consulta es de solo lectura y no repara datos, no concede autoridad y no conecta recuperación ni runtime.

**Estado: VALIDADO por el propietario; suite completa: 1136 tests en 9.985 s, todos OK.**
## 49. F2.3.39 — Validación semántica de tipos persistidos

La auditoría no acepta como íntegra una admisión solo porque el tipo de evidencia o autoridad coincida entre registros: también valida cada valor contra los enums canónicos. Los diagnósticos `INVALID_EVIDENCE_KIND` e `INVALID_AUTHORITY_KIND` quedan expuestos por recibo y en el resumen global.

Las pruebas fuerzan valores desconocidos en registros persistidos y confirman detección sin reparación. No se modifica el flujo de admisión ni se concede autoridad.

**Estado: VALIDADO por el propietario; suite completa: 1138 tests en 8.814 s, todos OK.**

## 50. F2.3.40 — Orden temporal del historial de emisores

La auditoría del inventario valida que `changed_at` sea no decreciente entre revisiones consecutivas. Detecta regresiones estrictas con `REGISTRY_TIMESTAMP_REGRESSION` y clasifica el registro como corrupto. Se permiten timestamps iguales y reactivaciones registradas mediante nuevas revisiones.

La prueba de corrupción controlada confirma que una revisión posterior retrodatada se detecta sin reparar datos. La auditoría sigue siendo de solo lectura; no autentica el reloj ni habilita autoridad, recuperación o runtime.

**Estado: VALIDADO por el propietario; suite completa: 1139 tests en 8.811 s, todos OK.**


## Ciclo 3.1 — Validación del gate CAM read-only

El propietario ejecutó la suite completa: **1,194 tests en 9.318 s, todos OK**. El gate local para `workspace.list`/`workspace.read` y la lectura dentro de la UoW SQLite quedan validados. No está conectado a CLI/runtime y no habilita escritura, shell ni ejecución multi-paso. El siguiente paso es diseñar el bootstrap confiable de consola, identidad canónica, proyecto/entorno y ownership de workspaces.

## 51. Decisión arquitectónica — Servicio central y clientes multiplataforma

**Decisión aprobada por el propietario: 16 de noviembre de 2026.**

Atlas se desplegará como un servicio central en el servidor Debian del propietario. La terminal, la futura aplicación móvil, el cliente de portátil y la interfaz web serán adaptadores de presentación que consumirán las mismas capacidades de aplicación mediante una frontera de acceso autenticada.

Principios obligatorios:

- **Autoridad central:** identidad canónica, CAM, Grants, proyectos, entornos, aprobaciones, estado de tareas, auditoría y coordinación de operaciones permanecen bajo control del servicio central.
- **Independencia de interfaz:** ninguna identidad, permiso o capacidad depende de usar una terminal, una cuenta Unix o un dispositivo específico.
- **Autenticación por cliente:** cada acceso remoto establece una sesión autenticada asociada a la identidad canónica y al dispositivo/sesión correspondiente. El UID Unix y las credenciales técnicas de servicios no se convierten en identidad del propietario.
- **Autorización centralizada:** todos los clientes pasan por los mismos controles CAM y las mismas políticas de aprobación. La interfaz no puede conceder, ampliar ni omitir permisos.
- **Aprobación remota:** las solicitudes que requieran intervención humana podrán presentarse y resolverse desde cualquier cliente autenticado, respetando el binding de la operación y la política de aprobación.
- **Revocación y auditoría:** las sesiones y dispositivos deberán poder revocarse; los accesos, decisiones y operaciones relevantes deberán ser auditables.
- **Ejecución confinada:** los clientes no ejecutan operaciones directamente en el servidor. Solicitan operaciones al servicio, que valida autoridad y delega en adaptadores confinados.

El bootstrap LOCAL inicial seguirá siendo un procedimiento administrativo explícito y separado del inicio de sesión cotidiano. Una vez establecida la identidad canónica del propietario, los clientes móviles/web se vincularán mediante un mecanismo de autenticación remota diseñado para ese propósito. No se presupone ni se implementa todavía un proveedor concreto de autenticación, protocolo de sesión, API pública, exposición a Internet o aplicación cliente.

El Trust Anchor externo continúa siendo opcional y diferido. Esta decisión no inicializa CAM, no crea identidades/Grants, no expone servicios de red y no habilita ejecución adicional.

**Consecuencia para la hoja de ruta:** antes de conectar clientes remotos, diseñar la frontera de autenticación, sesiones, registro/revocación de dispositivos y transporte seguro del servicio central. La CLI actual se conserva como un cliente/adaptador local, no como autoridad de seguridad.


## 52. Decisión arquitectónica — Atlas Workstation

**Decisión aprobada por el propietario: 16 de noviembre de 2026.** Diseño: [Atlas Workstation](design/atlas-workstation.md).

Atlas dispondrá de un entorno operativo propio para trabajar en proyectos. Workstation separa los workspaces persistentes de proyecto de los runtimes efímeros de tareas. La primera implementación objetivo utiliza contenedores Docker confinados, siempre detrás de un adaptador estrecho y una frontera de control validada.

Principios:
- El servicio central conserva identidad, CAM, Grants, aprobaciones, tareas y auditoría.
- Assistant/LLM no recibe acceso directo a shell del host, Docker socket ni rutas físicas arbitrarias.
- Los runtimes se ejecutan como no root, con filesystem/mounts explícitos, límites de recursos y red deshabilitada por defecto.
- Cada runtime recibe solo el workspace y las herramientas requeridas por la tarea.
- Los resultados, logs y artefactos se vinculan a una operación durable; un resultado desconocido no se trata como fallo ni como permiso para reintentar.
- Atlas Broker puede evaluarse como adaptador de control, pero su integración no se presume ni se amplía automáticamente.

Workstation es una base transversal de la Fase 4 y no reemplaza el Ciclo 3.2. El bootstrap confiable, identidad canónica, proyecto/entorno y ownership de workspace siguen siendo prerrequisitos para conectar ejecución. Esta decisión es documental: no crea contenedores, no cambia Docker/systemd/sudoers, no instala paquetes, no conecta runtime ni habilita shell arbitrario.


## 53. Actualización de arquitectura — Identity, AGENT delegation y Project/Environment lifecycle (18-11-2026)

Esta sección complementa el mapa F0 inicial. Describe componentes presentes en la rama `design/verified-agent-delegation-i3-2b`; no modifica la conclusión de que la consola conversacional aún no compone ni ejecuta capacidades protegidas.

### 53.1 Authentication e Identity Authority

- Authentication Authority mantiene autenticadores nativos y proofs de un solo uso; el almacenamiento conserva hashes/PHC y referencias digest-only, no contraseñas ni proofs reutilizables en claro.
- Identity Authority conserva el vínculo canónico entre sujetos nativos y agregados USER/AGENT. Los dominios USER y AGENT mantienen authorities y bindings separados.
- Los servicios de contexto verificado validan attestation, issuer, TTL, binding y estado/revisión canónicos. El flujo AGENT emite evidencia de delegación de corta duración y la revalida dentro de la UoW del consumidor.
- La existencia de estos servicios no significa que exista login público, API de autenticación, sesión de cliente desplegada o runtime AGENT habilitado.

### 53.2 Delegación AGENT y renovación de Grant

- La delegación es emitida y revocada por el propietario USER verificado; su scope declara acciones y recursos explícitos y no admite wildcard.
- El contexto verificado AGENT liga la identidad autenticada, issuer/binding, owner, delegación y revisiones canónicas.
- La solicitud de renovación delegada exige acción CAM explícita y cobertura exacta del conjunto de recursos del Grant, porque el flujo actual renueva el Grant completo.
- La aprobación permanece reservada al propietario USER verificado. La decisión revalida identidad, delegación, Grant y asociación Project–Environment dentro de la UoW compartida.
- Evidencia de delegación verificada no equivale a autorización CAM ni concede permiso por sí sola.

### 53.3 Project–Environment lifecycle y Workspace

- La relación Project–Environment es explícita y persistente; su identidad de par es estable y las transiciones de estado usan revisión CAS.
- El servicio lifecycle revalida USER y Platform Admin en una UoW compartida, y escribe el evento inmutable y la transición de asociación atómicamente.
- 7B.6A identificó que el repositorio Workspace general exponía una capacidad lifecycle demasiado amplia.
- 7B.6B separó el repositorio de asociaciones, el repositorio de Workspace y el writer lifecycle interno. La UoW general no expone el writer; la composición confiable lo entrega al servicio lifecycle mediante factories.
- El writer no autentica ni autoriza. La política permanece en `ProjectEnvironmentLifecycleService`; los triggers SQLite mantienen integridad/atomicidad, no sustituyen autorización.
- Workspace read-only consulta la asociación canónica y exige ACTIVE antes de resolver el mount.

### 53.4 Estado de validación y límites de composición

El propietario reportó la suite completa de **1,513 tests — OK** en Debian. La validación focalizada de 7B.6B y `compileall` siguen pendientes de confirmación en el corte del 18-11-2026. No se debe cerrar 7B.6B ni avanzar a 7B.6C hasta revisar esos resultados.

Ninguno de estos componentes está conectado al runtime conversacional. No hay habilitación de login público, endpoints protegidos, herramientas de consola, shell, Docker ni ejecución privilegiada. El siguiente incremento 7B.6C debe completar el inventario de imports/call-sites y revisar exports/capacidades antes de cualquier exposición adicional.
