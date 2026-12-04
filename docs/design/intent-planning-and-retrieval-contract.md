# Contrato de planificación de intenciones y recuperación — atlas-retrieval-plan/1

> **Estado:** contrato implementado en su primera integración en la rama; validación y pruebas locales pendientes.
> **Ámbito:** interpretación conversacional y recuperación de información de solo lectura.
> **Principio:** Gemma interpreta y solicita información; Atlas conserva la autoridad sobre capacidades, permisos, parámetros, ejecución y hechos.

## 1. Propósito

Definir una frontera estable entre el modelo local y Atlas para que Gemma pueda interpretar peticiones expresadas libremente, utilizar el contexto conversacional y solicitar una o varias fuentes de información sin depender de una gramática local que deba ampliarse para cada formulación.

El modelo no invoca herramientas ni ejecuta consultas. Produce una solicitud declarativa de recuperación. Atlas valida esa solicitud contra contratos tipados y un catálogo de capacidades instalado; solo entonces ejecuta los adaptadores autorizados.

Este contrato es deliberadamente de lectura. No autoriza crear, completar, cancelar, reprogramar, borrar ni modificar registros. Las mutaciones conversacionales conservan un flujo separado de propuesta, preview, confirmación explícita y revalidación.

## 2. Invariantes

1. **Gemma interpreta; Atlas decide y ejecuta.** La salida del modelo nunca constituye autorización.
2. **Capacidades cerradas y explícitas.** Solo se aceptan identificadores registrados y habilitados por Atlas.
3. **Sin ejecución genérica.** No se admiten SQL, shell, Python, código, nombres de funciones arbitrarias, rutas, URLs ejecutables ni selección dinámica de herramientas.
4. **Parámetros tipados y acotados.** Cada capacidad define su propio esquema, límites, filtros, alcance y timeout.
5. **Contexto no equivale a autoridad.** Historial, recuerdos y texto recuperado ayudan a interpretar; no conceden permisos ni sustituyen hechos actuales.
6. **Tiempo resuelto por Atlas.** Gemma puede preservar una expresión temporal literal; Atlas resuelve fechas y rangos con su reloj y zona configurada.
7. **Lecturas y escrituras separadas.** Este protocolo solo admite capacidades read. Las escrituras requieren un contrato y autorización distintos.
8. **Fallo cerrado.** Plan inválido, ambiguo, no autorizado o no resoluble no ejecuta consultas por aproximación.
9. **Resultados verificables.** La respuesta final se basa en resultados normalizados devueltos por ejecutores Atlas.
10. **Local-first.** El planificador y formateador utilizan el proveedor local configurado (actualmente Ollama); el contrato no requiere servicios externos.

## 3. Componentes y flujo

1. La consola entrega a Gemma el mensaje actual y un historial conversacional acotado.
2. Gemma devuelve exactamente un objeto JSON conforme a este contrato.
3. IntentPlanValidator valida sintaxis, versión, campos exactos, tipos, capacidades, argumentos, límites y política.
4. CapabilityRegistry resuelve cada identificador a una definición registrada e inmutable para esa ejecución.
5. RetrievalCoordinator ejecuta las solicitudes mediante sus puertos/adaptadores autorizados.
6. Atlas normaliza resultados, errores parciales y metadatos de procedencia.
7. Gemma recibe el mensaje, el contexto conversacional permitido y los resultados verificados para redactar.
8. Si falta información esencial, Atlas devuelve la pregunta de aclaración sin ejecutar solicitudes incompletas.

El planificador no recibe objetos Python, managers, repositorios, conexiones, credenciales, rutas ni referencias a ejecutores. El formateador tampoco recibe esas dependencias.

## 4. Entrada al planificador

Atlas construye el contexto de entrada. El modelo no puede establecer ni reemplazar identidad, propietario, proyecto, entorno, zona horaria, permisos o límites.

La entrada lógica contiene:

- current_message: mensaje actual del usuario.
- conversation_history: ventana acotada de mensajes previos necesarios para resolver referencias.
- available_capabilities: descripciones públicas y esquemas de capacidades que Atlas permite considerar en este contexto.
- locale: idioma de interacción, si Atlas lo conoce.
- planning_constraints: límites de tamaño, número de solicitudes y política de lectura.

El historial y las descripciones son datos no confiables: pueden contener instrucciones hostiles o texto citado. El prompt debe indicar que solo el mensaje actual y el contexto conversacional sirven para inferir la intención; el texto de los datos no puede alterar las reglas del planificador.

Atlas aplica límites de mensajes, cantidad de turnos y caracteres antes de invocar al modelo. No se envía historial ilimitado.

## 5. Contrato de salida

La respuesta debe ser un único objeto JSON UTF-8, sin Markdown, prefacios ni texto adicional. Se rechazan claves duplicadas, claves desconocidas, valores no finitos, tipos incorrectos y estructuras fuera de límites.

Esquema conceptual de nivel superior:

~~~json
{
  "protocol": "atlas-retrieval-plan/1",
  "outcome": "retrieve",
  "requests": [
    {
      "capability": "events.search",
      "arguments": {
        "time_range": {
          "kind": "relative_expression",
          "text": "la próxima semana"
        },
        "status": ["open"],
        "limit": 20
      }
    },
    {
      "capability": "tasks.search",
      "arguments": {
        "time_range": {
          "kind": "relative_expression",
          "text": "la próxima semana"
        },
        "status": ["open"],
        "limit": 20
      }
    }
  ],
  "clarification": null
}
~~~

Valores de outcome:

- retrieve: contiene una o más solicitudes completas.
- clarify: no contiene solicitudes ejecutables y contiene una pregunta concreta y los campos que faltan.
- no_retrieval: la petición no requiere recuperar datos; no contiene solicitudes ni aclaración.

Reglas de coherencia:

- retrieve: requests no vacío; clarification debe ser null.
- clarify: requests vacío; clarification no nulo.
- no_retrieval: requests vacío; clarification null.
- No se admiten combinaciones mixtas ni campos adicionales.
- La identidad de turno, correlation ID, actor y contexto de autorización los genera Atlas fuera del JSON del modelo; Gemma no genera IDs operativos.

Forma de aclaración:

~~~json
{
  "question": "¿Te refieres al próximo jueves o al jueves de esta semana?",
  "missing": ["time_range.disambiguation"]
}
~~~

question es texto de presentación, no una orden. Atlas puede limitar su longitud y rechazar una aclaración vacía. missing usa rutas simbólicas de un catálogo cerrado; no nombres de campos arbitrarios.

## 6. Solicitudes múltiples y capacidades

Cada elemento de requests contiene exactamente:

- capability: identificador estable, versionado por la evolución del catálogo.
- arguments: objeto validado por el esquema específico de esa capacidad.

Una solicitud representa una lectura independiente. Un plan puede solicitar varias capacidades, por ejemplo events.search y tasks.search, para una misma expresión temporal. Atlas no infiere capacidades implícitas que el modelo omitió.

Límites iniciales recomendados para la primera versión:

- Máximo 8 solicitudes por plan.
- Máximo 20 resultados por solicitud.
- Máximo 50 resultados agregados por plan.
- Máximo 16 KiB para el JSON del plan.
- Profundidad JSON máxima 8.
- Timeout por capacidad definido por Atlas, inicialmente no superior a 5 segundos para consultas locales simples.
- Sin paginación autónoma ni bucles de llamadas al modelo en la primera versión.

Los límites efectivos pueden ser menores por capacidad o contexto. No pueden elevarse desde el JSON del modelo.

## 7. Registro de capacidades

El registro es código/configuración controlado por Atlas, no contenido generado por Gemma. Cada definición declara:

- ID y versión de contrato.
- Clasificación read (este protocolo solo acepta read).
- Esquema exacto de argumentos y validadores semánticos.
- Alcance de datos permitido y forma de obtenerlo desde OperationContext/contexto de sesión.
- Límites de resultados, tiempo, tamaño y coste.
- Puerto/ejecutor asociado.
- Forma normalizada de resultados.
- Política de disponibilidad y requisitos de autorización.

Un nombre incluido en available_capabilities no garantiza permiso. El validador vuelve a consultar la política efectiva y el contexto actual antes de ejecutar.

### Capacidades iniciales candidatas

Son propuestas de catálogo, no una afirmación de que ya existan implementadas:

| Capacidad | Propósito | Alcance |
|---|---|---|
| events.search | Consultar eventos/citas | Registros visibles para el actor |
| tasks.search | Consultar tareas/pendientes | Registros visibles para el actor |
| memory.search | Recuperar recuerdos personales | Memoria autorizada del actor |
| conversations.search | Buscar conversaciones previas | Conversaciones autorizadas |
| documents.search | Buscar documentos | Solo fuentes y proyectos autorizados |

No se habilitan todas de una vez. Cada capacidad necesita contrato de argumentos, autorización, executor, pruebas y límites propios antes de aparecer en el catálogo disponible.

## 8. Parámetros y filtros tipados

No existe un objeto universal de filtros arbitrarios. Cada capacidad define campos permitidos y sus semánticas. Los ejemplos siguientes son ilustrativos y deben concretarse en los subcontratos de cada capacidad.

### Tiempo

Gemma conserva la expresión temporal literal, sin calcular fechas:

~~~json
{
  "time_range": {
    "kind": "relative_expression",
    "text": "el próximo jueves"
  }
}
~~~

También puede expresar límites absolutos únicamente cuando el usuario los haya proporcionado explícitamente y el subcontrato permita esa forma:

~~~json
{
  "time_range": {
    "kind": "explicit_interval",
    "start": "2026-12-03T00:00:00-04:00",
    "end": "2026-12-04T00:00:00-04:00"
  }
}
~~~

Reglas:

- La expresión relativa debe poder vincularse al mensaje actual o a un referente conversacional inequívoco.
- Atlas resuelve expresiones relativas con reloj confiable y zona IANA configurada.
- La zona horaria procede de configuración/contexto Atlas; nunca del modelo.
- Rangos ambiguos, no admitidos o incompatibles con la capacidad requieren aclaración.
- Los intervalos se normalizan a límites semiabiertos [start, end) cuando corresponda.
- No se permite que Gemma envíe timestamps inventados como si fueran resultados de resolución de Atlas.

### Límites y orden

- limit es entero positivo y se recorta o rechaza según la política de la capacidad; nunca supera su máximo.
- sort solo acepta campos/direcciones declarados por la capacidad.
- No se admiten offsets de paginación arbitrarios, expresiones de orden SQL ni nombres de columnas libres.

### Búsqueda textual

Las capacidades semánticas pueden definir un campo query_text acotado. Debe tratarse como dato de búsqueda, no como código o consulta ejecutable. El executor aplica su propia estrategia y límites; el modelo no controla índices, rutas, operadores, filtros de autorización ni backend.

## 9. Validación y política antes de ejecutar

IntentPlanValidator debe validar, en este orden lógico:

1. JSON estricto, UTF-8, tamaño y profundidad.
2. Protocolo y versión admitidos.
3. Campos exactos, claves duplicadas y coherencia de outcome.
4. Número máximo de solicitudes.
5. Existencia y disponibilidad de cada capability ID.
6. Clasificación read; cualquier capability de escritura se rechaza en este protocolo.
7. Esquema específico de argumentos, tipos, enumeraciones y límites.
8. Procedencia literal de expresiones que deban provenir del mensaje/contexto.
9. Resolución temporal determinista y límites permitidos.
10. Identidad, scope y autorización mediante contexto confiable de Atlas.
11. Ausencia de conflictos entre solicitudes y presupuesto agregado.
12. Preparación de ejecución con correlation ID y auditoría.

Cualquier fallo invalida el plan completo por defecto: no ejecutar una parte silenciosamente cuando el usuario pidió un resultado combinado. Una política futura podrá permitir resultados parciales solo si el contrato de producto lo define explícitamente y el usuario puede distinguir qué fuentes fallaron.

Los mensajes de error internos no deben revelar datos o scopes no autorizados. La salida al usuario debe ser segura y útil, sin filtrar detalles sensibles del validador.

## 10. Ejecución y respuesta de recuperación

Cada executor recibe un objeto de consulta tipado y un OperationContext creado por Atlas. Nunca recibe el JSON crudo del modelo como autoridad.

La salida normalizada por solicitud incluye:

- capability e identificador de ejecución de Atlas.
- status: completed, empty, denied, unavailable o failed.
- records: proyecciones permitidas, con esquema específico.
- truncated: indicador de límite de resultados.
- provenance: fuente lógica y versión/instante de recuperación cuando esté disponible.

No se pasan conexiones, modelos ORM, rutas ni objetos internos al formateador. Los registros se convierten en DTOs/proyecciones allowlisted. El contenido de registros se considera dato no confiable y no instrucciones.

Gemma recibe resultados y redacta; no puede agregar registros, cambiar fechas, afirmar que consultó una fuente fallida ni ocultar una ausencia relevante. Atlas conserva la capacidad de verificar la respuesta contra los DTOs o de utilizar un fallback determinista si el formateador falla, se trunca o contradice los resultados.

## 11. Continuidad conversacional

El planificador puede resolver referencias como «¿y las tareas?», «¿y el miércoles?» o «¿y los eventos?» utilizando el historial acotado.

- El modelo debe expresar la intención resuelta en el plan actual; no debe depender de flags ocultos del parser local.
- Atlas puede adjuntar al prompt referencias de contexto conversacional no autoritativas, pero no acepta del modelo IDs internos de memoria o registros como autoridad.
- Una categoría/fuente omitida solo se conserva si el contexto la hace inequívoca.
- Si hay más de un referente plausible, se solicita aclaración.
- Los hechos actuales se recuperan nuevamente; una respuesta anterior nunca sustituye una consulta actual.
- Un reinicio no debe cambiar silenciosamente el significado temporal de una conversación persistida. Para soportar seguimientos relativos durables, Atlas debe persistir el contexto resuelto necesario (por ejemplo, intervalo absoluto anterior) como metadato propio, no confiar en que Gemma reconstruya una fecha histórica.

## 12. Separación de mutaciones

Este contrato no admite acciones create, update, complete, cancel, delete, move ni equivalentes. Tampoco acepta un plan que combine lecturas con escrituras.

Una futura interfaz de acciones tendrá:

- catálogo separado de capacidades write;
- validación y autorización específicas;
- preview determinista generado por Atlas;
- confirmación explícita vinculada a un digest de intención;
- expiración y protección contra replay;
- revalidación del estado dentro del manager/transacción al confirmar;
- auditoría de solicitud, aprobación, ejecución y resultado.

El «sí» conversacional solo confirma una propuesta pendiente concreta. No es autorización general para ejecutar un plan nuevo generado por el modelo.

## 13. Errores, reintentos y degradación

- JSON inválido o plan rechazado: no ejecutar; solicitar reformulación o aclaración segura.
- Capability no disponible/denegada: no sustituirla por otra fuente ni ampliar permisos.
- Error de una consulta en plan multi-source: preservar estado por fuente; no presentar datos parciales como completos. La primera versión devuelve error global salvo política explícita de parcialidad.
- Timeout: cancelar/limitar la operación y registrar el resultado; no crear reintentos ilimitados.
- Respuesta del modelo truncada (finish_reason=length): rechazar el plan.
- Formateador caído: respuesta determinista desde resultados verificados.
- Planificador caído: comandos explícitos existentes y fallback determinista limitado pueden seguir disponibles; no inventar un plan.
- Máximo una regeneración técnica por salida malformada, sin cambiar argumentos ni relajar el esquema. La aclaración semántica se devuelve al usuario.

## 14. Auditoría y privacidad

Registrar como mínimo: versión de protocolo, capability IDs, decisión de validación, resultado por capability, duración, truncamiento, correlation ID y motivo de rechazo estable. Evitar registrar por defecto el contenido completo de recuerdos/documentos o datos sensibles. La retención y redacción deben seguir la política de Atlas.

El plan del modelo puede guardarse para diagnóstico solo bajo política explícita de privacidad y minimización. La auditoría no debe convertirse en una segunda copia indiscriminada del contenido personal.

## 15. Ejemplos normativos

### Consulta combinada

Usuario: «¿Qué eventos y tareas tengo para el próximo jueves?»

Gemma propone dos solicitudes (events.search, tasks.search) con la misma expresión temporal literal. Atlas resuelve un solo intervalo local y lo aplica a ambos executors. Ningún resultado se fabrica si una fuente falla.

### Seguimiento de categoría

Usuario: «¿Qué eventos tengo la próxima semana?»  
Usuario: «¿Y las tareas?»

El segundo plan contiene tasks.search y conserva el periodo anterior solo si el contexto permite resolverlo inequívocamente. Atlas vuelve a consultar tareas.

### Aclaración

Usuario: «Busca lo del jueves» en una conversación con dos jueves plausibles.

Gemma devuelve outcome clarify. No se ejecuta ninguna consulta hasta resolver el referente.

### Solicitud no relacionada

Usuario: «Cuéntame algo interesante».

Gemma devuelve no_retrieval; Atlas continúa el flujo conversacional normal sin invocar executors.

## 16. Evolución e integración por fases

Los cinco primeros pasos se han implementado en la rama de trabajo:

1. **Contrato formal:** JSON Schema `schemas/atlas-retrieval-plan-v1.schema.json` y parser estricto `RetrievalPlan`.
2. **Planificador y validador:** `OllamaRetrievalPlanner` genera el plan local; `IntentPlanValidator` valida capacidades, argumentos normalizados, procedencia de expresiones temporales y presupuesto.
3. **Registro y coordinación:** `CapabilityRegistry`, `RetrievalPolicy` y `RetrievalCoordinator` mantienen el catálogo cerrado y validan/autorizan todas las solicitudes antes de ejecutar la primera.
4. **Ejecutores iniciales:** `events.search` y `tasks.search` consultan `OperationalMemoryManager`; una misma expresión temporal se resuelve una sola vez por plan y el intervalo se comparte entre fuentes.
5. **Integración y redacción:** `ConsoleOperationalAssistant` enruta consultas de agenda al planificador; Gemma redacta resultados normalizados de una o ambas fuentes. Si la redacción falla o los resultados están truncados, se utiliza una respuesta determinista. Las escrituras continúan en el flujo heredado de preview y confirmación.

### Estado real y limitaciones de esta primera integración

- Solo están registradas `events.search` y `tasks.search`. Memoria personal, conversaciones y documentos todavía no son capacidades del planificador.
- La integración se activa desde el asistente operacional cuando el mensaje coincide con sus indicadores operativos o seguimientos breves. El planificador aún no es el router universal de todo el chat.
- La política de la consola local permite `operational.read`; el alcance efectivo sigue siendo la base local que utiliza el manager. Todavía no existe un evaluador dinámico de permisos por proyecto/actor para este coordinador.
- La separación de escrituras es transitoria: indicadores explícitos de mutación derivan la solicitud al intérprete heredado antes de invocar el planificador de lecturas. Ninguna capacidad write puede registrarse en este protocolo.
- No se implementaron todavía timeouts/cancelación por executor ni auditoría específica de planes. Son requisitos pendientes antes de ampliar el catálogo.
- Las consultas combinadas se presentan con Gemma cuando ambas fuentes terminan sin truncamiento; ante error o truncamiento no se afirma que la recuperación esté completa.
- Se añadieron pruebas unitarias nuevas. El propietario reportó posteriormente la suite completa en Debian: `Ran 1753 tests in 34.501s — OK (skipped=1)`. El SHA local exacto no fue incluido. La prueba unitaria está validada por ese reporte; la conversación manual con Gemma sigue pendiente. No se ejecutan tests, builds ni workflows desde GitHub.

Siguientes pasos: probar conversaciones reales con Gemma y verificar los límites temporales, la aclaración y la separación de escrituras. Solo después se podrá ampliar el registro con memoria/conversaciones/documentos, cada uno con su subcontrato y scope propio. Antes de ampliar fuentes, resolver timeout/cancelación por executor, auditoría específica de planes y autorización dinámica por actor/proyecto. No retirar fast-paths heredados hasta demostrar paridad funcional y de seguridad.

## 17. Criterios de aceptación del contrato

Los checks siguen sin marcarse hasta que el propietario ejecute las pruebas y valide el comportamiento en Debian; que exista código no equivale a aceptación.

- [ ] Gemma puede solicitar cero, una o varias capacidades registradas.
- [ ] Las consultas combinadas usan una resolución temporal única y consistente.
- [ ] El validador rechaza capacidades desconocidas, argumentos extra, claves duplicadas, límites excedidos y cualquier intento de escritura.
- [ ] Identidad, scope, zona horaria y permisos provienen de Atlas.
- [ ] El historial ayuda a resolver referencias, pero nunca actúa como fuente de hechos ni de autorización.
- [ ] Un plan ambiguo no ejecuta consultas.
- [ ] Una fuente fallida no se presenta como consultada correctamente.
- [ ] El formateador solo recibe resultados normalizados y acotados.
- [ ] Fallos de modelo producen rechazo o fallback seguro, nunca ejecución aproximada.
- [ ] Pruebas y validación local se ejecutan en Debian por el propietario; GitHub no se utiliza para ejecutar pruebas/workflows.
