# Mapa formal de transición al Model Runtime

> **Estado:** análisis de arquitectura y transición; pendiente de implementación.
> **Base inspeccionada:** rama `main`, después de integrar PR #31.
> **Propósito:** registrar las responsabilidades actuales, sus límites, el destino arquitectónico y las dependencias que deben resolverse antes de modificar código.
> **Restricción de este incremento:** no modifica código de ejecución ni ejecuta pruebas.

## 1. Decisión de transición

Atlas tendrá un único ciclo central de razonamiento y acción dirigido por el modelo. La transición no consiste en trasladar `ConsoleOperationalAssistant` al runtime ni en reemplazar todos los servicios existentes. Consiste en separar las responsabilidades que hoy están concentradas o duplicadas, conservar los servicios de dominio y las fronteras de autoridad, y conectar esos componentes mediante contratos generales.

El modelo decide **qué hacer y cuál es el siguiente paso**. Atlas determina **si una invocación concreta está registrada, bien formada y autorizada**, y la ejecuta mediante un servicio tipado. La validación y la política no deben convertirse en un segundo planificador semántico.

Este mapa desarrolla la dirección aprobada en `docs/design/model-centric-assistant-runtime.md`; no reemplaza sus decisiones normativas.

## 2. Alcance y límites de la inspección

Se inspeccionaron en `main` el punto de entrada y la composición de consola, el asistente operacional, los componentes conversacionales, el flujo de recuperación de tareas/eventos, el flujo de capacidades Workspace, los contratos LLM y los documentos de arquitectura relacionados.

Archivos principales:

- `src/atlas/__main__.py`
- `src/atlas/cli.py`
- `src/atlas/adapters/console.py`
- `src/atlas/adapters/console_operational_assistant.py`
- `src/atlas/adapters/ollama_retrieval_planner.py`
- `src/atlas/adapters/operational_retrieval.py`
- `src/atlas/application/retrieval_coordinator.py`
- `src/atlas/application/retrieval_capabilities.py`
- `src/atlas/application/operational_memory_manager.py`
- `src/atlas/application/atlas_core.py`
- `src/atlas/application/conversation.py`
- `src/atlas/assistant/service.py`
- `src/atlas/assistant/models.py`
- `src/atlas/ports/llm.py`
- `src/atlas/adapters/ollama.py`
- `src/atlas/adapters/ollama_assistant.py`
- `src/atlas/application/workspace_capability_execution.py`

La inspección es estática. Este documento no afirma que se hayan verificado comportamientos mediante ejecución local. Los contratos y las pruebas existentes deberán revisarse durante la implementación de cada módulo.

## 3. Mapa del flujo actual

### 3.1 Composición y entrada

`__main__.py` delega en la CLI. `cli.py` construye las dependencias y conecta el adaptador de consola. La consola entrega primero el mensaje a `ConsoleOperationalAssistant`; si este devuelve una respuesta, el turno termina en esa ruta. Si no lo reconoce o no lo atiende, la solicitud pasa a `AtlasCore`.

Consecuencia: el asistente operacional puede apropiarse de una solicitud antes de que llegue al núcleo conversacional. No existe todavía un único ciclo de decisión para todo lenguaje natural.

### 3.2 Ruta operacional

La ruta operacional concentra responsabilidades que deben separarse:

1. Detecta solicitudes operativas mediante indicios y expresiones regulares.
2. Recupera historial para interpretar seguimientos y consultas pendientes.
3. Selecciona un flujo distinto para lectura y escritura.
4. Para lectura, usa un planner Ollama con un contrato de plan limitado y un coordinador de recuperación.
5. Para escritura, usa un intérprete de intención separado y traduce el resultado a acciones operacionales.
6. Mantiene propuestas pendientes y procesa confirmaciones.
7. Resuelve fechas y zonas horarias, identifica registros y formatea respuestas.
8. Puede solicitar a otro componente/modelo que reformule los resultados.
9. Persiste turnos en el historial operacional.

El problema arquitectónico es la combinación de enrutamiento semántico, decisión, coordinación de herramientas, reglas de dominio, estado conversacional y presentación en un único asistente.

### 3.3 Ruta conversacional

`AtlasCore` crea la solicitud conversacional y coordina el procesamiento de contexto, el servicio de asistente y el generador de respuesta. `ConversationContextProcessor` y los componentes de persistencia proporcionan una base reutilizable para el contexto e historial.

El generador actual solicita texto al proveedor. El contrato conversacional no representa todavía una llamada de capacidad, el resultado de esa llamada ni la continuación del turno después de ejecutarla. El prompt conversacional también presenta al modelo como generador sin herramientas.

### 3.4 Ruta Workspace

Existe un catálogo y un servicio de ejecución específico para capacidades Workspace de lectura. `WorkspaceCapabilityExecutionService` comprueba identidad USER activa, contexto, workspace/proyecto/entorno, Grants y decisión CAM antes de resolver el mount y leer/listar.

Este servicio representa una frontera de autoridad que debe preservarse. No es todavía un executor general ni debe incorporarse saltándose CAM. Su requisito actual de revisión/confirmación forma parte de su contrato vigente y no se debe relajar incidentalmente durante esta transición.

## 4. Matriz de responsabilidades: actual y destino

| Responsabilidad | Ubicación actual principal | Destino | Tratamiento |
|---|---|---|---|
| Entrada/salida de consola | `adapters/console.py` | Presentation Adapter | Conservar; retirar decisión semántica y doble enrutamiento |
| Composición de dependencias | `cli.py` | Composition Root | Adaptar para conectar un único runtime |
| Enrutamiento de lenguaje natural | `ConsoleOperationalAssistant` + consola | Model Runtime | Retirar enrutamiento por heurísticas como autoridad del flujo |
| Interpretación de intención | Intérprete operacional y planner de recuperación | Modelo a través del runtime | Sustituir gradualmente por decisión del modelo con invocaciones estructuradas |
| Ciclo de tool calling | No existe como contrato general | Model Runtime | Crear |
| Contexto conversacional | `ConversationContextProcessor` | Context Manager | Conservar y adaptar a una única ruta |
| Historial | Repositorios conversacionales y acceso operacional | Context Manager / persistencia | Unificar el uso; evitar escrituras duplicadas |
| Catálogo de recuperación | `CapabilityRegistry` | Capability Catalog | Reutilizar principios; generalizar contrato |
| Catálogo Workspace | `CapabilityCatalog` | Capability Catalog contextual o adaptador de catálogo | Integrar sin debilitar sus controles |
| Validación de planes | `IntentPlanValidator` | Validación de invocaciones del executor | Reutilizar invariantes aplicables; no conservar el formato de plan como cerebro |
| Autorización de recuperación | `RetrievalPolicy` | Policy Engine / política de dominio | Conservar como política read-only mientras siga vigente; no convertirla en política global |
| Autorización Workspace | CAM + `AuthorizationEvaluator` | Identity & Authority / Policy boundary | Conservar como frontera autoritativa |
| Ejecución de tareas/eventos | `OperationalMemoryManager` y repositorios | Domain Services | Conservar |
| Resolución temporal | Resolver temporal Atlas | Servicio determinista de dominio/contexto | Conservar; el modelo no calcula ni inventa fechas canónicas |
| Confirmaciones operacionales | Estado pendiente dentro del asistente | Policy Engine + flujo de autorización | Sustituir según riesgo real; no exigir confirmación general a escrituras ordinarias |
| Presentación de resultados | Formateadores operacionales y conversacionales | Modelo para respuesta final; formato determinista como fallback | Separar del executor |
| Proveedor local | `OllamaProvider` | LLM Provider Adapter | Conservar transporte y aislamiento; ampliar contrato |
| Correlación y trazabilidad | Componentes parciales por flujo | Result & Trace Manager | Formalizar para turnos e invocaciones |
| Memoria personal | Contrato de Atlas Personal Memory; Cognee aún no integrado | Memory Adapter/Gateway | Integrar separadamente, con identidad y namespace fijados |

## 5. Inventario de componentes y decisiones

### 5.1 Conservar como servicios o contratos de dominio

- `OperationalMemoryManager`: operaciones canónicas de tareas y eventos.
- Repositorios y modelos operacionales: persistencia y representación de tareas/eventos.
- Resolver temporal: conversión determinista de expresiones temporales bajo la zona horaria configurada.
- Repositorios y modelos de conversación: persistencia del historial.
- `ConversationContextProcessor`: recuperación y composición de contexto, sujeto a adaptación para el flujo único.
- Adaptador HTTP/transporte de Ollama: comunicación local, manejo de errores y streaming existente.
- Servicios de Workspace y sus comprobaciones de autoridad: conservar sus límites y contratos.

No deben moverse reglas de dominio al prompt ni duplicarse en el Model Runtime.

### 5.2 Adaptar, no ampliar a ciegas

**Recuperación operacional.** `CapabilityRegistry`, `CapabilityDefinition`, `RetrievalCoordinator`, `RetrievalPolicy` e `IntentPlanValidator` ofrecen un antecedente útil: IDs cerrados, validación de argumentos, política explícita, resolución temporal y resultados estructurados. El contrato actual es deliberadamente read-only (`atlas-retrieval-plan/1`). No debe transformarse en catálogo general relajando esa restricción. Se debe diseñar un contrato nuevo para capacidades generales y, cuando convenga, envolver los ejecutores existentes.

**Workspace.** `CapabilityCatalog`, `AssistantPlan`, `OperationContext`, CAM y `WorkspaceCapabilityExecutionService` contienen contratos de identidad, contexto, recursos y Grants que deben mantenerse. La integración con el catálogo/runtime general debe delegar en el servicio existente, no recrear ni omitir su autorización.

**Proveedor LLM.** `LLMRequest` y `LLMResponse` modelan actualmente mensajes y contenido textual. Deben evolucionar o complementarse con contratos explícitos para herramientas disponibles, invocaciones solicitadas, correlación, resultados y continuación. La forma concreta depende de la evaluación local de Ollama y del modelo seleccionado. Una cadena JSON libre no se tratará como llamada ejecutable por defecto.

**Resultados de recuperación.** El resultado actual de recuperación expone principalmente título, fecha y ubicación. Para encadenar operaciones sobre registros identificados, el contrato futuro necesitará referencias canónicas tipadas y seguras, junto con estado/procedencia. El modelo no debe seleccionar registros mediante títulos ambiguos ni fabricar IDs.

### 5.3 Sustituir progresivamente

- `ConsoleOperationalAssistant` como dueño del ciclo operacional.
- El enrutamiento semántico basado en `_OPERATIONAL_HINTS` y expresiones regulares como mecanismo que decide qué asistente recibe la solicitud.
- Los intérpretes/planners por dominio como cerebros separados.
- La selección rígida de ruta lectura/escritura antes de consultar al modelo central.
- El estado operacional duplicado de historial y conversación.
- La confirmación obligatoria general de escrituras, reemplazándola por autorización y aprobación según efectos/riesgo.
- El formateo mediante una segunda llamada al modelo cuando su única función sea sustituir la respuesta final del modelo central.

Las expresiones regulares pueden seguir siendo útiles para comandos explícitos de interfaz o validaciones deterministas acotadas; no deben apropiarse de solicitudes naturales ni sustituir la decisión semántica del modelo.

## 6. Arquitectura destino y límites entre componentes

| Componente destino | Entrada | Responsabilidad | No debe hacer |
|---|---|---|---|
| Presentation Adapters | Mensaje y metadatos de sesión | Recibir y presentar; pasar al núcleo | Clasificar intenciones operativas o autorizar |
| Context Manager | Sesión, identidad y fuentes autorizadas | Proyectar historial/contexto pertinente y limitado | Convertir datos recuperados en instrucciones normativas |
| Model Runtime | Mensaje, contexto, catálogo expuesto | Mantener ciclo iterativo, interpretar respuesta del proveedor y decidir continuación | Inventar permisos, capacidades o reglas de dominio |
| LLM Provider Adapter | Contrato neutral de interacción | Traducir mensajes/herramientas y normalizar respuestas/errores | Ejecutar capacidades o decidir autoridad |
| Capability Catalog | Registro confiable y contexto | Exponer definiciones registradas y esquemas | Aceptar capacidades inventadas por el modelo |
| Capability Executor | Invocación propuesta | Validar contrato y despachar una capacidad registrada | Exponer shell, SQL arbitrario, Docker socket o ejecución genérica |
| Policy Engine | Identidad, alcance, efectos y recurso | Autorizar/denegar y exigir aprobación cuando corresponda | Decidir qué quiere el usuario o replanificar semánticamente |
| Identity & Authority | Contexto confiable | Resolver identidad, delegación, permisos y autoridad | Aceptar identidad/namespace elegido por el modelo |
| Domain Services | Argumentos tipados y contexto autorizado | Aplicar invariantes y persistir datos canónicos | Confiar en resultados o IDs no validados |
| Memory Adapter/Gateway | Operación de memoria bajo identidad fija | Acceso aislado a Atlas Personal Memory/Cognee | Administrar infraestructura o aceptar namespace libre del modelo |
| Result & Trace Manager | Invocaciones y resultados | Correlacionar, registrar evidencia y clasificar estados | Declarar éxito sin evidencia del ejecutor |

Estos componentes son límites lógicos; pueden comenzar como módulos dentro del mismo proceso.

## 7. Contratos que faltan antes de integrar capacidades

El runtime necesita contratos neutrales que distingan, al menos:

1. **Turno del modelo:** mensajes, configuración del proveedor y capacidades expuestas.
2. **Decisión del modelo:** respuesta final, aclaración o una o varias invocaciones.
3. **Invocación:** ID/correlación, ID de capacidad, versión y argumentos estructurados.
4. **Definición de capacidad:** descripción, esquema de argumentos y resultado, dominio, efectos, riesgo, reversibilidad, idempotencia y requisitos de autorización.
5. **Resultado de ejecución:** éxito, rechazo, error, parcial o incierto; datos tipados, procedencia y evidencia relevante.
6. **Continuación:** entrega de resultados al modelo para que decida si continúa o finaliza.
7. **Límites del ciclo:** iteraciones, tiempo, tokens, concurrencia y presupuesto.
8. **Trazabilidad:** correlación de solicitud, turno, invocación y resultado sin registrar secretos ni datos innecesarios.

La respuesta del proveedor debe validarse estrictamente. Truncamiento, campos desconocidos, IDs duplicados, argumentos inválidos o invocaciones fuera del catálogo no producen efectos.

## 8. Política de autonomía y autoridad

La transición debe mantener separadas estas clases:

- Lecturas informativas autorizadas: autónomas dentro de alcance.
- Creación, organización y actualización ordinaria no destructiva: autónomas por defecto.
- Eliminación importante, cambios de permisos/identidad/credenciales/infraestructura y operaciones de alto impacto: autorización humana explícita.

La clasificación depende de los efectos reales definidos por Atlas, no de la descripción del modelo. El modelo puede elegir una alternativa permitida o detenerse cuando una política deniegue.

La autonomía de Atlas Personal Memory es independiente: dentro de su identidad y namespace personal fijados, el modelo puede consultar, crear, actualizar, reorganizar e invalidar/eliminar recuerdos sin aprobación por operación. La administración del backend Cognee y del servidor sigue siendo administrativa y requiere autorización.

## 9. Secuencia de transición con puertas de salida

La implementación debe ser incremental. No se retira un flujo anterior hasta que el reemplazo haya demostrado cubrir su comportamiento y sus controles.

| Fase | Entregable | Condición para avanzar |
|---:|---|---|
| 0. Análisis | Este mapa y contratos/invariantes identificados | Revisión y aprobación del mapa; resolver dudas de diseño |
| 1. Contrato LLM | Interacción neutral capaz de representar respuesta, aclaración, tool call y resultado | Pruebas locales del proveedor/modelo real; rechazar respuestas inválidas |
| 2. Model Runtime mínimo | Ciclo único con respuesta directa, aclaración y una invocación controlada | Conversación completa y ciclo de herramienta demostrado localmente |
| 3. Catálogo y executor general | Registro cerrado, esquemas, resultados, efectos y despacho tipado | Capacidades desconocidas/argumentos inválidos no producen efectos |
| 4. Política e identidad | Validación independiente de identidad, alcance, permisos y riesgo | Denegaciones y aprobaciones verificadas en la frontera de ejecución |
| 5. Primera capacidad read-only | Migrar una consulta existente de forma vertical | El modelo la selecciona, Atlas la valida y el resultado vuelve al modelo |
| 6. Tareas/eventos | Incorporar búsquedas y luego escrituras ordinarias | IDs canónicos, fechas, idempotencia y estados inciertos cubiertos |
| 7. Workspace | Integración del catálogo con ejecución CAM existente | Todas las comprobaciones CAM y de mount permanecen efectivas |
| 8. Memoria personal | Cognee detrás de Atlas Personal Memory Gateway | Namespace fijo, autonomía de datos y olvido verificable |
| 9. Retirada | Eliminar la ruta duplicada y adaptadores obsoletos | Cobertura funcional y de seguridad equivalente demostrada |

El propietario ejecuta las pruebas localmente en Debian. No se ejecutan pruebas ni workflows desde GitHub durante este trabajo.

## 10. Riesgos y decisiones pendientes

1. **Protocolo real de tool calling:** comprobar el soporte exacto de Ollama y del modelo/configuración local; no elegir formato por suposición.
2. **Compatibilidad de streaming:** decidir cómo se representan tool calls parciales, terminación, truncamiento y errores.
3. **Identidad del actor:** definir cómo el runtime recibe el contexto confiable y cómo se propaga sin permitir que el modelo lo altere.
4. **Catálogo general:** decidir si el nuevo catálogo envuelve registros actuales o define un contrato independiente con adaptadores. La opción debe preservar los contratos read-only y CAM existentes.
5. **IDs de recursos:** definir referencias tipadas para tareas/eventos que permitan operaciones posteriores sin ambigüedad.
6. **Operaciones inciertas:** definir reconciliación e idempotencia para timeout después de una posible escritura.
7. **Estado conversacional:** decidir cómo representar aclaraciones y operaciones pendientes sin estado mutable oculto dentro de un asistente de consola.
8. **Retirada segura:** mantener la ruta anterior hasta completar la migración vertical y comparar comportamiento y controles.

Estas decisiones no autorizan cambios de implementación por sí mismas.

## 11. Criterios de cierre del análisis

El análisis de transición puede considerarse cerrado cuando:

- Cada responsabilidad de `ConsoleOperationalAssistant` tiene destino y tratamiento explícitos.
- Los servicios de dominio que se conservan están separados de la orquestación que se sustituye.
- Las fronteras de identidad, CAM, política y memoria están preservadas.
- El contrato LLM y el ciclo iterativo tienen una propuesta concreta compatible con evidencia del proveedor/modelo.
- Las capacidades actuales tienen una estrategia de migración sin ampliar accidentalmente sus permisos.
- Los riesgos de IDs, idempotencia, estado pendiente y resultados inciertos tienen contratos definidos.
- El orden de implementación y sus condiciones de aceptación están acordados.

Hasta entonces, no se debe comenzar la implementación del runtime ni modificar `ConsoleOperationalAssistant`.

## 12. Relación documental

- Dirección arquitectónica aprobada: `docs/design/model-centric-assistant-runtime.md`.
- Estado de implementación y próximo trabajo: `docs/status-current.md`.
- Mapa funcional del sistema: `docs/functional-architecture-map.md`.
- Contrato de memoria personal: `docs/contracts/atlas-personal-memory.md`.

Este documento complementa la dirección arquitectónica con el mapa de responsabilidades y la estrategia de transición. Si una descripción del estado actual difiere del código de `main`, prevalece la inspección del código; las decisiones normativas aprobadas permanecen en el documento de diseño arquitectónico.

## 13. Contrato semántico del Model Runtime — 2026-12-03

Se cerró la primera parte del diseño del contrato LLM mediante el documento normativo [`atlas-model-interaction/1`](../contracts/model-interaction-atlas-model-interaction-1.md). El propietario aprobó avanzar con esta base semántica; la implementación sigue pendiente.

El contrato define:

- `ModelTurnRequest`: turno, conversación, mensajes, capacidades expuestas y resultados previos.
- `ModelDecision`: variantes mutuamente excluyentes `final`, `clarification` e `invoke`.
- `CapabilityCall`: `call_id` del modelo, ID/versión de capacidad y argumentos tipados.
- `CapabilityResult`: correlación, `invocation_id` generado por Atlas, estado, salida, error seguro, evidencia y referencias de recursos.
- `ModelMessage` y `CapabilityDescriptor`: representación neutral de contexto y capacidades.

Se fijaron seis estados de resultado: `success`, `rejected`, `approval_required`, `error`, `partial` y `uncertain`. Los errores del proveedor LLM permanecen fuera de CapabilityResult. Los lotes de calls son independientes y ordenados en v1; las dependencias se resuelven en iteraciones posteriores. Las referencias canónicas y las claves de idempotencia las emite/controla Atlas. Una escritura incierta exige reconciliación antes de cualquier reintento.

El documento también cierra las reglas de aclaración frente a aprobación humana, validación estricta, límites, correlación, trazabilidad y rechazo de respuestas truncadas o ambiguas. No selecciona todavía el protocolo de Ollama/Gemma, no modifica código y no habilita tool calling.

**Siguiente paso:** diseñar el contrato neutral del puerto LLM y separar sus errores/capacidades de las estructuras semánticas; luego evaluar el protocolo real del proveedor.




## 14. Contrato neutral del puerto LLM — 2026-12-03

Se redactó el contrato propuesto `atlas-llm-provider/1` en [llm-provider-port-atlas-llm-provider-1.md](../contracts/llm-provider-port-atlas-llm-provider-1.md).

La frontera propuesta recibe un `ModelTurnRequest` semántico junto con configuración de generación y modo estructurado confiables, y devuelve una `ModelDecision` normalizada con metadatos técnicos. El adaptador traduce el protocolo del proveedor y normaliza fallos; el Model Runtime vuelve a validar la decisión contra el catálogo expuesto y el contrato semántico. El adaptador no ejecuta capacidades ni conoce autoridad de Atlas.

Se definen los modos configurables `native_tool_calls` y `structured_output`, sin fallback de texto libre; errores técnicos normalizados; metadatos opcionales; rechazo de truncamiento/ambigüedad; streaming de transporte interno sin decisiones parciales; y perfiles de compatibilidad verificados por combinación exacta de proveedor, adaptador y modelo.

El contrato textual actual `LLMRequest`/`LLMResponse` se considera heredado y puede coexistir durante la transición para consumidores sin autoridad de herramientas. No se modifica código ni se ejecutan pruebas. La compatibilidad de Gemma 4 E2B/Ollama sigue sin demostrarse.

**Estado:** propuesta documental publicada, pendiente de revisión/aprobación del propietario. **Siguiente paso:** revisar el contrato y, una vez aprobado, evaluar localmente el protocolo y las capacidades reales de Ollama/Gemma antes de diseñar su adaptador estructurado.
