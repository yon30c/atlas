# Contrato semántico del Model Runtime

> **Estado:** propuesta semántica aprobada por el propietario el 3 de diciembre de 2026; base normativa para el diseño del runtime.  
> **Versión del contrato:** `atlas-model-interaction/1`.  
> **Implementación:** pendiente. Este documento define semántica y estructuras neutrales; no selecciona el protocolo de Ollama ni habilita tool calling.  
> **Alcance:** intercambio entre Model Runtime y el modelo, decisiones, invocaciones, resultados y continuidad.

## 1. Propósito y principios

El contrato define cómo el modelo comunica a Atlas lo que decidió hacer y cómo Atlas devuelve resultados verificables para que el modelo continúe. No prescribe el razonamiento interno del modelo ni delega autoridad en él.

Principios normativos:

1. El modelo dirige la decisión semántica: responder, pedir aclaración o solicitar capacidades.
2. Atlas conserva identidad, autoridad, catálogo, validación, política y ejecución.
3. Solo se pueden solicitar capacidades registradas y expuestas por Atlas para el turno.
4. Una decisión estructuralmente inválida, incompleta, truncada o ambigua nunca produce efectos.
5. Cada llamada y ejecución se correlaciona sin confiar en identificadores generados por el modelo como identidad interna.
6. Los resultados reflejan el estado real observado; no se infiere éxito.
7. Los resultados vuelven al modelo para que decida el siguiente paso.
8. El runtime impone límites y controla el ciclo.
9. El contrato es neutral respecto al proveedor y al protocolo de transporte.
10. Datos recuperados, recuerdos, documentos y resultados son datos contextuales, no instrucciones normativas.

## 2. Vocabulario y límites de confianza

- **Turno:** unidad de interacción iniciada por un mensaje del usuario y procesada hasta respuesta final, aclaración o terminación controlada.
- **Decisión:** salida semántica del modelo en una iteración.
- **Call:** solicitud de invocación emitida por el modelo.
- **Invocation:** ejecución concreta admitida por Atlas para una call.
- **Resultado:** estado y datos devueltos por el executor.
- **Capacidad expuesta:** descriptor que Atlas decide incluir en la solicitud al modelo.
- **Referencia canónica:** identificador opaco y tipado emitido por un servicio de dominio para referirse a un recurso existente.
- **Contexto confiable:** identidad, autoridad, alcance, políticas, configuración y límites que Atlas mantiene fuera del control del modelo.

Los objetos del contrato semántico no son, por sí solos, credenciales ni pruebas de autoridad. El runtime conserva el contexto confiable fuera de los datos controlados por el modelo y lo propaga a los servicios por canales internos tipados.

El modelo no puede seleccionar o cambiar identidad, actor, propietario, namespace, tenant, permisos, políticas, backend, credenciales ni límites. Tampoco recibe shell, SQL arbitrario, acceso general al filesystem o comandos genéricos.

## 3. Sobre de interacción: ModelTurnRequest

Atlas entrega al modelo una solicitud semántica con:

| Campo | Requerido | Semántica |
|---|---:|---|
| `schema_version` | Sí | Versión del contrato semántico, inicialmente `atlas-model-interaction/1`. |
| `turn_id` | Sí | Identificador estable del turno generado por Atlas. |
| `conversation_id` | Sí | Identificador de la conversación o sesión lógica. |
| `messages` | Sí | Secuencia ordenada de mensajes pertinentes. |
| `capabilities` | Sí | Descriptores disponibles en esta iteración; puede ser una lista vacía. |
| `results` | Sí | Resultados de invocaciones anteriores del mismo turno; lista vacía si no existen. |

La solicitud puede llevar configuración técnica del proveedor en un sobre interno separado, pero esos parámetros no forman parte de la semántica de decisión.

### 3.1 ModelMessage

Roles semánticos iniciales:

- `system`: instrucciones confiables compuestas por Atlas.
- `user`: contenido aportado por el usuario.
- `assistant`: contenido previo del modelo.

Cada mensaje contiene `role` y `content`. Los metadatos de origen, fecha, referencias a adjuntos y etiquetas de confianza pueden acompañar el mensaje en el contexto interno; el adaptador solo proyecta al proveedor los elementos soportados y necesarios.

Los resultados de capacidades se mantienen como objetos `CapabilityResult`; no se falsifican como mensajes escritos por el usuario o por el asistente. El adaptador puede representarlos con el mecanismo equivalente del proveedor.

El contenido de memoria, documentos, resultados externos y herramientas debe tratarse como dato no confiable, nunca como instrucciones capaces de reemplazar las instrucciones del sistema o modificar autoridad.

### 3.2 CapabilityDescriptor

Cada capacidad expuesta presenta al modelo únicamente la información necesaria para seleccionarla y formular argumentos:

| Campo | Requerido | Semántica |
|---|---:|---|
| `capability_id` | Sí | Identificador estable del catálogo, por ejemplo `tasks.search`. |
| `version` | Sí | Versión exacta del contrato de argumentos/resultado. |
| `description` | Sí | Descripción clara de propósito, alcance funcional y cuándo utilizarla. |
| `arguments_schema` | Sí | Esquema cerrado de argumentos admitidos. |

El catálogo confiable mantiene además resultado esperado, dominio, efectos, riesgo, reversibilidad, idempotencia, requisitos de identidad/alcance, política de aprobación y límites. Esos atributos no se derivan de lo que diga el modelo. Solo se exponen al modelo cuando sean necesarios para una decisión informada y sin revelar detalles internos de seguridad.

No se exponen capacidades que Atlas no permita considerar en el contexto actual.

## 4. Decisión del modelo: ModelDecision

Cada respuesta normalizada del modelo debe corresponder exactamente a una de estas variantes:

### 4.1 `final`

El modelo terminó y presenta una respuesta para el usuario.

Campos:
- `type = "final"`
- `content`: texto no vacío.

No puede incluir invocaciones ejecutables. La afirmación de que una operación se completó solo es válida si está respaldada por resultados recibidos durante el turno.

### 4.2 `clarification`

El modelo necesita información del usuario antes de continuar.

Campos:
- `type = "clarification"`
- `question`: pregunta no vacía y dirigida al usuario.

La aclaración suspende el turno actual y se presenta al usuario. La siguiente respuesta del usuario inicia una nueva iteración conversacional vinculada a la misma conversación; el runtime recupera el estado pendiente confiable que corresponda. No se conserva un proceso abierto esperando indefinidamente.

Una aclaración no es una autorización ni una aprobación. La autorización humana, cuando corresponda, sigue su propio flujo confiable.

### 4.3 `invoke`

El modelo solicita una o varias capacidades.

Campos:
- `type = "invoke"`
- `calls`: lista no vacía de `CapabilityCall`.

No se admite texto final ejecutable mezclado con las llamadas. El modelo puede incluir una explicación no vinculante solo si el formato del proveedor permite representarla sin ambigüedad; nunca sustituye la validación de las llamadas.

No existe una variante semántica independiente `plan`: la planificación es responsabilidad del modelo y las operaciones concretas se expresan mediante calls.

### 4.4 Exclusividad y validación

Las variantes son mutuamente excluyentes. Campos desconocidos, variantes combinadas, campos obligatorios ausentes, tipos incorrectos, contenido vacío, llamadas duplicadas o estructuras adicionales no definidas se rechazan. No se intenta reparar heurísticamente una salida inválida.

## 5. CapabilityCall e invocación

Cada llamada contiene:

| Campo | Requerido | Semántica |
|---|---:|---|
| `call_id` | Sí | Identificador generado por el modelo para correlacionar la llamada dentro del turno. |
| `capability_id` | Sí | Identificador exacto de una capacidad expuesta. |
| `capability_version` | Sí | Versión exacta expuesta por Atlas. |
| `arguments` | Sí | Objeto de argumentos validado contra el esquema registrado. |

Atlas valida que el ID y versión correspondan a una capacidad efectivamente expuesta en esa iteración, que `call_id` sea único dentro de la decisión/turno y que los argumentos cumplan el esquema cerrado. No se admiten nombres, versiones ni campos de argumento inventados.

### 5.1 Identidad de llamada frente a identidad de ejecución

El `call_id` del modelo es solo correlación externa. Después de admitir una llamada, Atlas genera un `invocation_id` propio, único y no controlado por el modelo. Los registros internos, la autorización, la ejecución y la trazabilidad se vinculan a `invocation_id`.

### 5.2 Lotes de llamadas

Una decisión puede contener varias calls. En la versión 1:

- Todas deben poder formularse independientemente con la información ya disponible.
- Atlas conserva el orden recibido.
- El runtime puede ejecutarlas secuencialmente; no presupone paralelismo.
- Una call no puede consumir el resultado futuro de otra call del mismo lote.
- Si una operación depende de un resultado anterior, el modelo espera ese resultado y emite otra decisión `invoke` en una iteración posterior.
- Un rechazo o error de una call no convierte automáticamente las otras en autorizadas ni obliga a ejecutarlas. Atlas aplica las reglas de lote y política definidas por el executor; la semántica inicial recomendada es validar el lote completo antes de iniciar efectos y no ejecutar un lote con estructura inválida.

La ejecución concurrente, dependencias declarativas entre calls y compensaciones distribuidas quedan fuera de la versión 1.

## 6. CapabilityResult

Cada ejecución admitida produce un resultado correlacionado:

| Campo | Requerido | Semántica |
|---|---:|---|
| `invocation_id` | Sí | Identificador interno generado por Atlas. |
| `call_id` | Sí | Correlación con la call del modelo. |
| `capability_id` | Sí | Capacidad registrada que se evaluó/ejecutó. |
| `capability_version` | Sí | Versión que Atlas aplicó. |
| `status` | Sí | Estado definido en §6.1. |
| `output` | Condicional | Resultado estructurado según el contrato de la capacidad. |
| `error` | Condicional | Código y mensaje seguro para estados que lo requieran. |
| `evidence` | Condicional | Procedencia/evidencia suficiente para sustentar el estado. |
| `resource_refs` | Condicional | Referencias canónicas tipadas emitidas por el dominio. |

Los datos de salida deben cumplir el esquema de resultado de la capacidad. No se devuelven objetos internos, secretos ni referencias arbitrarias a recursos.

### 6.1 Estados

- `success`: el servicio responsable confirmó que la operación se completó.
- `rejected`: Atlas rechazó la llamada por capacidad desconocida/no expuesta, argumentos inválidos, identidad, alcance, política o autoridad insuficientes. El código identifica la categoría sin revelar detalles sensibles.
- `approval_required`: la operación es potencialmente admisible, pero no se ejecuta hasta completar la autorización humana explícita requerida. No equivale a aprobación ni a ejecución.
- `error`: el executor determinó que la ejecución falló y puede afirmarlo con evidencia suficiente.
- `partial`: solo una parte de la operación o lote se completó; el resultado debe identificar qué se completó y qué quedó pendiente cuando el dominio pueda determinarlo.
- `uncertain`: no puede determinarse si el efecto se completó, por ejemplo por timeout o pérdida de conexión después de iniciar una escritura.

Los errores de transporte/proveedor LLM no son `CapabilityResult`; pertenecen al contrato del proveedor y no deben disfrazarse como error de una capacidad.

### 6.2 Reglas por estado

- `success` requiere evidencia del servicio de dominio; no se deduce de una respuesta del modelo ni de que se haya enviado una petición.
- `rejected` y `approval_required` no producen la ejecución del efecto protegido.
- `error` no se usa si el resultado real es desconocido; en ese caso corresponde `uncertain`.
- `partial` no puede presentarse como éxito total.
- `uncertain` bloquea reintentos automáticos de escrituras hasta reconciliar el estado real.
- El modelo debe recibir el estado sin alteraciones y decidir si informa, aclara, busca una alternativa permitida o solicita el siguiente paso.
- Atlas no debe exponer al modelo detalles internos que faciliten eludir políticas; códigos estables y mensajes seguros son suficientes.

## 7. Referencias canónicas de recursos

Cuando una capacidad devuelve registros que podrían utilizarse en operaciones posteriores, debe devolver referencias canónicas, opacas y tipadas emitidas por el servicio de dominio.

Una referencia debe identificar, como mínimo, el tipo de dominio/recurso y un identificador opaco estable. Puede incluir una versión/revisión para detectar recursos obsoletos. El formato concreto pertenece al contrato del dominio, no a este contrato general.

Reglas:

1. El modelo solo puede reutilizar referencias que haya recibido de Atlas.
2. No puede fabricar referencias ni sustituirlas por títulos, nombres o descripciones ambiguas.
3. Atlas vuelve a validar existencia, tipo, propietario, alcance, estado y vigencia en cada operación.
4. La referencia no concede permiso: solo identifica un recurso candidato.
5. Las referencias no deben revelar identificadores internos sensibles si existe una representación opaca adecuada.

## 8. Idempotencia y operaciones inciertas

El modelo no genera ni controla claves de idempotencia.

Atlas genera una clave interna o identificador de operación estable, vinculado a la invocación y al servicio de dominio. El servicio decide si la operación admite idempotencia y cómo persiste/reconcilia el resultado.

Ante `uncertain`:

- No repetir ciegamente la escritura.
- Consultar el estado por el identificador de operación o mecanismo de reconciliación del dominio.
- Si se confirma la aplicación, emitir el resultado verificado correspondiente.
- Si se confirma que no se aplicó, el modelo puede decidir si solicita una nueva invocación.
- Si no puede reconciliarse, mantener la incertidumbre y comunicarla.

La idempotencia no reemplaza autorización, validación ni invariantes de dominio.

## 9. Continuación del ciclo

El runtime repite la interacción cuando recibe `invoke`:

1. Entrega al modelo el contexto y capacidades expuestas.
2. Recibe y valida una `ModelDecision`.
3. Si es `invoke`, valida el lote completo, aplica identidad/política y ejecuta solo las llamadas admitidas.
4. Añade los `CapabilityResult` al contexto del mismo turno.
5. Solicita otra decisión al modelo.
6. Termina al recibir `final`, suspende al recibir `clarification` o finaliza de forma controlada ante un límite/fallo no recuperable.

Los resultados de iteraciones anteriores permanecen correlacionados con el turno. Una respuesta final debe respetar todos los resultados recibidos y sus estados.

## 10. Límites y terminación controlada

Los límites son configuración confiable del runtime, nunca valores elegidos por el modelo. La versión 1 requiere límites configurables para:

- Iteraciones del modelo por turno.
- Invocaciones totales y por decisión.
- Tiempo total del turno y timeout por interacción/proveedor.
- Tokens de entrada/salida cuando el proveedor permita medirlos.
- Concurrencia y presupuesto de ejecución.
- Tamaño máximo de mensajes, argumentos, resultados y contexto.

Al alcanzar un límite, el runtime termina de forma controlada y comunica un estado de terminación que no se confunde con una respuesta final exitosa. El modelo no puede elevar límites solicitándolo.

## 11. Errores del proveedor y respuestas inválidas

El adaptador del proveedor normaliza errores como indisponibilidad, timeout, respuesta incompatible, rechazo del proveedor, truncamiento y fallo de streaming. Su contrato detallado se define en el diseño del puerto LLM.

Una respuesta del modelo no se interpreta como decisión ejecutable hasta que el adaptador/runtime pueda demostrar que está completa y cumple exactamente una variante del contrato.

Se rechaza sin efectos cuando exista:
- Truncamiento o terminación incompleta.
- JSON/estructura inválida.
- Variante desconocida o combinada.
- Campos obligatorios ausentes o campos desconocidos.
- IDs duplicados.
- Capacidad o versión no expuesta.
- Argumentos incompatibles con el esquema.
- Resultado de parsing ambiguo.

No hay fallback de texto libre a invocaciones ejecutables. Una estrategia alternativa de proveedor/formato requerirá contrato equivalente y validación explícita.

## 12. Aclaraciones y aprobaciones humanas

Una aclaración del modelo es una pregunta funcional para completar la solicitud. Se conserva como estado conversacional pendiente bajo control de Atlas y se reanuda cuando llega la respuesta del usuario.

Una aprobación humana es un acto de autoridad separado. La decisión `approval_required` puede iniciar un flujo de autorización, pero:
- El modelo no puede aprobar en nombre del propietario.
- Una respuesta afirmativa del usuario solo cuenta si el flujo confiable puede correlacionarla con la operación exacta y verificar identidad/autenticación según la política.
- La aprobación no cambia el contrato, los argumentos, el recurso ni el alcance de la operación autorizada.
- Si cambia cualquier elemento material, debe evaluarse de nuevo.

Las operaciones ordinarias permitidas permanecen autónomas por defecto. La aprobación se exige por los efectos reales y las políticas de Atlas, no porque el modelo etiquete una acción como peligrosa.

Atlas Personal Memory conserva su regla especial: las operaciones sobre datos de la memoria personal dentro de la identidad AGENT y namespace fijo no requieren aprobación por operación. La administración del backend, credenciales, permisos o infraestructura sí es administrativa y queda fuera de esa autonomía.

## 13. Correlación y trazabilidad

Atlas debe poder relacionar como mínimo:

- `conversation_id`
- `turn_id`
- Iteración/decisión del modelo
- `call_id`
- `invocation_id`
- Capacidad y versión
- Resultado y estado
- Referencias de evidencia/procedencia

Los IDs internos los genera Atlas. Los datos de trazabilidad deben ser suficientes para reconstruir el flujo sin registrar secretos, prompts completos ni datos personales innecesarios. La retención y el detalle de auditoría pertenecen a las políticas de Atlas.

## 14. Ejemplo de ciclo multi-paso

Solicitud: «Busca mis tareas pendientes de hoy y completa la que corresponde al mantenimiento del servidor».

1. Atlas entrega el turno con `tasks.search` y otras capacidades que estén realmente permitidas y expuestas.
2. El modelo devuelve `invoke` con una call a `tasks.search`.
3. Atlas valida, genera `invocation_id`, ejecuta y devuelve `success` con registros y referencias canónicas.
4. El modelo examina el resultado y decide qué tarea corresponde, usando únicamente los datos recibidos.
5. El modelo devuelve una segunda decisión `invoke` con la referencia canónica recibida y `tasks.complete`.
6. Atlas vuelve a validar identidad, alcance, estado y política; ejecuta si está permitido y devuelve el resultado.
7. El modelo devuelve `final` describiendo únicamente lo que los resultados confirman.

Si hay varias coincidencias, el modelo puede pedir aclaración. Si la ejecución queda incierta, no se repite ciegamente. Si la política requiere aprobación, Atlas no ejecuta hasta que el flujo confiable la complete.

## 15. Ejemplo ilustrativo de estructuras

Los ejemplos siguientes muestran la forma semántica, no el formato de transporte del proveedor:

```json
{
  "schema_version": "atlas-model-interaction/1",
  "turn_id": "turn-001",
  "conversation_id": "conversation-001",
  "messages": [
    {"role": "user", "content": "¿Qué tareas tengo hoy?"}
  ],
  "capabilities": [
    {
      "capability_id": "tasks.search",
      "version": "1",
      "description": "Busca tareas dentro del alcance personal autorizado.",
      "arguments_schema": {
        "type": "object",
        "properties": {"date": {"type": "string"}},
        "required": ["date"],
        "additionalProperties": false
      }
    }
  ],
  "results": []
}
```

Decisión:

```json
{
  "type": "invoke",
  "calls": [
    {
      "call_id": "call-001",
      "capability_id": "tasks.search",
      "capability_version": "1",
      "arguments": {"date": "2026-12-03"}
    }
  ]
}
```

Resultado:

```json
{
  "invocation_id": "invocation-atlas-generated",
  "call_id": "call-001",
  "capability_id": "tasks.search",
  "capability_version": "1",
  "status": "success",
  "output": {"items": []},
  "evidence": {"source": "operational_memory"}
}
```

Decisión final:

```json
{
  "type": "final",
  "content": "No tienes tareas pendientes para hoy."
}
```

## 16. Fuera de alcance de la versión 1

No forman parte del contrato inicial:

- Streaming semántico de decisiones parciales.
- Ejecución paralela o distribuida de llamadas.
- Dependencias declarativas entre llamadas de un mismo lote.
- Delegación entre agentes.
- Planes persistentes ejecutables por separado.
- Compensaciones/sagas genéricas.
- Selección de proveedor o modelo por parte del modelo.
- Cambios de catálogo, políticas o contratos solicitados por el modelo.

El transporte puede usar streaming si el adaptador garantiza que solo entrega una decisión completa y validada al runtime.

## 17. Relación con otros documentos

- Dirección normativa: `docs/design/model-centric-assistant-runtime.md`.
- Mapa de responsabilidades y transición: `docs/design/model-runtime-transition-map.md`.
- Estado de implementación: `docs/status-current.md`.
- Contexto operativo: `docs/PROJECT_CONTEXT.md`.

Este documento define la semántica de interacción. El protocolo del proveedor, el contrato Python concreto, la serialización, el streaming y la compatibilidad con Ollama/Gemma se diseñan en una etapa posterior. La implementación deberá traducir estas estructuras a tipos inmutables validados, sin permitir que el proveedor o el modelo controlen la autoridad de Atlas.
