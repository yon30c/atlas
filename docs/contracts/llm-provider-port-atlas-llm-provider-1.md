# Contrato del puerto neutral de proveedores LLM

> **Estado:** propuesta de contrato v1 para revisión; derivada de la dirección arquitectónica y del contrato semántico aprobados el 3 de diciembre de 2026.
> **Versión:** `atlas-llm-provider/1`.
> **Implementación:** pendiente. No habilita tool calling, no selecciona todavía el protocolo concreto de Ollama/Gemma y no declara capacidades reales de ningún modelo.
> **Alcance:** frontera entre Model Runtime y un adaptador de proveedor LLM.

## 1. Propósito

Este contrato define cómo Atlas solicita una decisión al modelo y cómo recibe una respuesta completa, normalizada y neutral respecto al proveedor.

El puerto debe permitir sustituir Ollama por otro proveedor sin modificar el Model Runtime ni los servicios de dominio. Los adaptadores traducen formatos, transporte y errores específicos; no deciden la intención de negocio, no ejecutan capacidades y no poseen autoridad de Atlas.

Este contrato complementa, y no reemplaza:

- `atlas-model-interaction/1`: semántica de `ModelTurnRequest`, `ModelDecision`, calls y resultados.
- `model-centric-assistant-runtime.md`: responsabilidades y ciclo arquitectónico del runtime.

## 2. Principios normativos

1. El runtime entrega una solicitud semántica completa y recibe una decisión semántica normalizada.
2. El adaptador oculta el protocolo, los nombres de campos y los formatos específicos del proveedor.
3. El modelo y el proveedor no eligen proveedor, modelo, endpoint, credenciales, identidad, actor, namespace, permisos, política ni límites.
4. El adaptador no ejecuta capacidades, no consulta repositorios de dominio y no evalúa autoridad.
5. Solo una respuesta completa y estructuralmente normalizable puede convertirse en una finalización satisfactoria.
6. El runtime vuelve a validar la decisión contra el turno, el catálogo realmente expuesto y los contratos vigentes.
7. Texto libre nunca se interpreta heurísticamente como una llamada ejecutable.
8. Los errores del proveedor son distintos de los resultados de capacidades.
9. Los metadatos técnicos son informativos y no constituyen evidencia de una operación de dominio.
10. La versión 1 no entrega decisiones parciales ni invocaciones mientras la generación sigue abierta.

## 3. Componentes y responsabilidades

### 3.1 Model Runtime

- Construye `ModelTurnRequest` desde el contexto confiable de Atlas.
- Selecciona el proveedor/modelo desde configuración confiable de composición.
- Aplica límites de turno y configuración de generación.
- Llama al puerto.
- Recibe una decisión normalizada o un fallo tipado.
- Valida la decisión semántica contra el contrato `atlas-model-interaction/1`, las capacidades expuestas y el estado actual del turno.
- Decide si continúa, ejecuta capacidades mediante el executor, aclara o termina.

El runtime no inspecciona payloads nativos de Ollama ni de otro proveedor.

### 3.2 LLM Provider Port

Define la interfaz neutral de una generación completa. No contiene HTTP, sockets, JSON de Ollama, nombres de modelos concretos ni dependencias de SDK.

### 3.3 Provider Adapter

- Traduce `ModelTurnRequest` al formato del proveedor.
- Selecciona el mecanismo de salida configurado y previamente verificado para ese proveedor/modelo.
- Convierte la respuesta nativa completa en una variante `ModelDecision`.
- Normaliza metadatos y errores técnicos.
- Rechaza respuestas incompletas, ambiguas, malformadas o incompatibles.
- No repara heurísticamente respuestas ni convierte prosa en llamadas.

### 3.4 Exclusiones del adaptador

El adaptador no puede:

- Ejecutar `CapabilityCall` ni llamar al Capability Executor.
- Conocer o seleccionar identidad, actor, propietario, permisos, Grants, CAM o políticas.
- Cambiar el catálogo o inventar capacidades.
- Conceder aprobación humana.
- Abrir bases de datos, acceder a memoria o resolver referencias de recursos.
- Reintentar por su cuenta una decisión o una operación de dominio.
- Cambiar el modelo o proveedor como fallback silencioso.

## 4. Interfaz conceptual v1

La interfaz lógica es:

```python
class LLMProvider(Protocol):
    def complete(self, request: LLMCompletionRequest) -> LLMCompletion:
        ...
```

El método es síncrono desde la perspectiva del contrato: solo retorna cuando existe una finalización completa o levanta un error tipado. La implementación interna puede usar I/O asíncrono o streaming de transporte, siempre que no filtre decisiones parciales al runtime.

### 4.1 LLMCompletionRequest

Solicitud inmutable creada por Atlas:

| Campo | Requerido | Semántica |
|---|---:|---|
| `request_id` | Sí | Identificador de correlación generado por Atlas para esta interacción con el proveedor. |
| `model_request` | Sí | Objeto semántico `ModelTurnRequest` completo. |
| `generation` | Sí | Parámetros técnicos confiables de generación. |
| `response_mode` | Sí | Modo de salida que Atlas configuró y verificó para el adaptador/modelo. |

El identificador no lo genera el modelo y no concede autoridad. No debe confundirse con `turn_id`, `call_id` ni `invocation_id`.

### 4.2 GenerationConfig

Parámetros neutrales y acotados, configurados por Atlas:

| Campo | Requerido | Semántica |
|---|---:|---|
| `max_output_tokens` | Sí | Límite positivo de tokens de salida. |
| `temperature` | No | Número finito entre 0 y 2 inclusive. |
| `top_p` | No | Número finito mayor que 0 y menor o igual que 1. |
| `seed` | No | Entero no negativo cuando el proveedor ofrece soporte equivalente. |

Los campos opcionales pueden omitirse si el proveedor no los soporta. No se acepta un diccionario arbitrario de opciones nativas: cualquier extensión futura debe ser explícita, tipada y versionada. Los timeouts, cancelación y presupuestos globales los controla el runtime; un timeout local del adaptador no puede ampliar el presupuesto del turno.

El adaptador no debe simular equivalencia entre parámetros que tengan semánticas distintas. Si un parámetro solicitado es obligatorio para la política de ejecución y no puede respetarse, la solicitud falla como característica no soportada.

### 4.3 ResponseMode

La v1 define dos modos internos configurables:

- `native_tool_calls`: el adaptador usa llamadas estructuradas nativas del proveedor y las traduce a `ModelDecision.invoke`; también debe representar `final` y `clarification` sin ambigüedad.
- `structured_output`: el adaptador solicita una salida estructurada conforme a un esquema compatible y la convierte a una variante semántica.

El modo no lo escoge el modelo. Lo configura Atlas para una combinación concreta de proveedor, modelo y versión de adaptador, después de verificarla localmente. El nombre de modo es neutral; no implica que todos los proveedores implementen las mismas funciones.

No existe modo `free_text_fallback`. Si el proveedor/modelo no puede producir de forma fiable una decisión estructurada, no se expone como proveedor apto para el runtime de capacidades. Puede seguir utilizándose en una ruta conversacional textual heredada que no tenga autoridad para ejecutar acciones, pero esa ruta no satisface este contrato.

## 5. LLMCompletion

Una finalización satisfactoria devuelve:

| Campo | Requerido | Semántica |
|---|---:|---|
| `request_id` | Sí | Debe coincidir exactamente con el ID de la solicitud. |
| `decision` | Sí | Una instancia normalizada de `ModelDecision` según `atlas-model-interaction/1`. |
| `metadata` | Sí | Metadatos técnicos normalizados; puede contener campos opcionales ausentes. |

El adaptador debe garantizar que la respuesta del proveedor representa una finalización completa antes de devolver `LLMCompletion`. El runtime no debe aceptar una finalización cuyo `request_id` no corresponda a la solicitud pendiente.

### 5.1 Responsabilidad de normalización y validación

El adaptador realiza la normalización de transporte/formato:

- Valida la forma externa de la respuesta del proveedor según el protocolo y la versión de adaptador admitidos. Los campos técnicos adicionales del envelope nativo no se convierten automáticamente en parte del contrato semántico; pueden ignorarse si no afectan la interpretación.
- Comprueba que existe exactamente una representación inequívoca de decisión.
- Convierte la variante a los tipos neutrales `final`, `clarification` o `invoke`.
- Valida tipos básicos, campos requeridos, ausencia de campos desconocidos dentro de la decisión semántica y completitud del formato.
- Comprueba la señal de finalización del proveedor y rechaza truncamiento o generación interrumpida.

El runtime realiza la validación semántica dependiente de Atlas:

- La versión semántica corresponde a la solicitud.
- Las capacidades invocadas fueron expuestas en esa iteración.
- ID y versión de capacidad coinciden exactamente.
- Los argumentos cumplen el esquema confiable registrado.
- Los `call_id` son únicos en el ámbito requerido.
- Las referencias, estados y límites se ajustan al turno y a las reglas de `atlas-model-interaction/1`.

El adaptador no duplica ni sustituye las comprobaciones de autoridad del runtime/executor. Una decisión normalizada no está autorizada por el mero hecho de que el adaptador la haya producido.

### 5.2 ProviderMetadata

Metadatos opcionales, cuando el proveedor los entregue de forma fiable:

| Campo | Requerido | Semántica |
|---|---:|---|
| `provider_id` | Sí | Identificador estable del adaptador/proveedor, por ejemplo `ollama`. |
| `model_id` | Sí | Modelo que el proveedor informa que atendió la solicitud. |
| `provider_completion_id` | ID opaco de finalización del proveedor, si existe. |
| `finish_reason` | Valor normalizado: `completed`, `output_limit`, `tool_calls`, `content_filtered` o `other`. |
| `input_tokens` | Conteo de entrada si el proveedor lo informa. |
| `output_tokens` | Conteo de salida si el proveedor lo informa. |
| `provider_duration_ms` | Duración informada por el proveedor, si existe. |

Los conteos y tiempos son metadatos informativos: no son límites autoritativos ni deben sustituir las mediciones del runtime. El proveedor/modelo efectivo debe ser compatible con la configuración fijada por Atlas; una sustitución no solicitada se rechaza o se trata como incompatibilidad según el perfil del adaptador.

No se almacenan por defecto payloads completos, prompts renderizados, cadenas de pensamiento, cabeceras con secretos ni cuerpos de error sin filtrar. El registro de auditoría utiliza correlación y metadatos mínimos.

## 6. Errores normalizados

Una generación fallida no devuelve una `LLMCompletion` parcial. El puerto comunica el fallo mediante una jerarquía neutral, por ejemplo:

```python
class LLMProviderError(Exception):
    code: LLMProviderErrorCode
    retryable: bool
    request_dispatched: bool | None
```

La forma Python exacta puede variar, pero el significado y los códigos siguientes son parte del contrato.

| Código | Significado | Regla |
|---|---|---|
| `unavailable` | Proveedor no accesible o servicio no disponible. | No existe decisión utilizable. |
| `timeout` | Se agotó el tiempo permitido. | No existe decisión utilizable; no ampliar el límite automáticamente. |
| `rate_limited` | El proveedor limitó la solicitud. | Respetar cualquier espera solo si el runtime la permite dentro de su presupuesto. |
| `request_rejected` | El proveedor rechazó la solicitud o parámetros. | No repetir sin corregir configuración/solicitud. |
| `context_limit` | Contexto de entrada excede el límite del modelo/proveedor. | No truncar mensajes confiables silenciosamente. |
| `unsupported_feature` | El modo o característica requerida no está soportado. | No degradar a texto libre. |
| `invalid_response` | Respuesta externa inválida, JSON malformado o estructura incompatible. | No producir decisión. |
| `incomplete_response` | Salida truncada, interrumpida o sin señal de finalización válida. | No ejecutar nada de esa salida. |
| `content_filtered` | El proveedor informa que filtró o bloqueó la salida. | No inferir una decisión ausente. |
| `refused` | El proveedor/modelo informa una negativa explícita en un campo o estado estructurado. | No convertirla en una decisión ejecutable ni inventar una respuesta final. |
| `provider_internal` | Fallo interno del proveedor no clasificable con mayor precisión. | No exponer detalles sensibles. |
| `cancelled` | La solicitud fue cancelada por el runtime. | No entregar fragmentos como decisión. |

`retryable` es una indicación técnica del adaptador, no una orden. El runtime decide si reintenta según presupuesto, política y contexto. El adaptador no reintenta automáticamente. Un reintento de generación puede producir una decisión diferente; por ello debe quedar trazado como un intento nuevo y no confundirse con la misma finalización.

`request_dispatched` indica si el adaptador sabe que la petición salió hacia el proveedor. Puede ser desconocido. Este campo sirve para diagnóstico y no significa que se haya ejecutado una capacidad: ninguna capacidad se ejecuta dentro del adaptador. Los fallos del proveedor no se convierten en `CapabilityResult.error` ni `uncertain`.

El error expuesto al runtime incluye código estable y mensaje seguro. Detalles nativos, cuerpos HTTP, trazas, prompts o secretos se conservan solo en diagnóstico local protegido si una política explícita lo permite.

## 7. Completitud, truncamiento y formato

Una respuesta solo puede producir `LLMCompletion` si:

1. El transporte finalizó correctamente.
2. La respuesta externa se pudo decodificar completamente.
3. El proveedor indica una finalización válida, no truncada ni cancelada.
4. Existe exactamente una decisión semántica.
5. La decisión puede normalizarse sin inferencias heurísticas.
6. Los campos y tipos cumplen el contrato semántico.

Si el proveedor indica límite de tokens, la salida se considera incompleta salvo que el adaptador pueda demostrar que el formato de decisión quedó completo y que el protocolo del proveedor define inequívocamente esa condición como finalización válida. La política conservadora de v1 es rechazar `output_limit` como `incomplete_response`.

No se acepta:
- JSON parcial o reparado automáticamente.
- Campos desconocidos o variantes combinadas.
- Tool calls parciales.
- Texto que parece una llamada pero no está representado por el mecanismo estructurado configurado.
- Una respuesta final mezclada con invocaciones.
- Continuar desde fragmentos de una generación fallida.
- Convertir errores del proveedor en una respuesta funcional inventada.

## 8. Streaming

El streaming semántico queda fuera de v1.

Un adaptador puede consumir internamente NDJSON, SSE u otro streaming de transporte, pero debe acumular y validar la finalización antes de devolver `LLMCompletion`. No puede enviar al runtime llamadas parciales ni permitir que se ejecuten antes de recibir la decisión completa.

La presentación de tokens parciales al usuario pertenece a una futura extensión separada y no puede comprometer la semántica de decisiones o acciones. Esa extensión requerirá definir cancelación, retractación, cierre, errores tardíos y garantías de no ejecución de invocaciones incompletas.

## 9. Capacidades del proveedor/modelo

La compatibilidad no se deduce del nombre del proveedor ni del modelo. Atlas mantendrá un perfil confiable por combinación de:

- proveedor/adaptador y su versión;
- identificador exacto del modelo;
- modo de respuesta configurado;
- características verificadas (por ejemplo, tool calls estructuradas, salida estructurada y límites conocidos);
- evidencia y fecha de validación local.

El perfil lo administra la configuración/composición confiable de Atlas. El modelo no puede declararse compatible ni habilitar características.

Una actualización del proveedor, del modelo, del adaptador o de su configuración puede invalidar la evidencia y exigir repetir la validación. Si no existe evidencia vigente para el modo requerido, el runtime no expone capacidades ejecutables a esa combinación.

Para Gemma 4 E2B mediante Ollama no se presupone soporte nativo de tool calling ni cumplimiento de salida estructurada. Se deberá verificar el protocolo real, la versión exacta de Ollama y el artefacto/modelo instalado mediante pruebas locales antes de seleccionar el modo.

## 10. Configuración, seguridad y observabilidad

- Endpoint, credenciales, proveedor y modelo se configuran fuera de los mensajes controlados por el modelo.
- Las credenciales no se incluyen en `ModelTurnRequest`, prompts, metadatos ni errores visibles.
- Los límites globales de tiempo, tokens, iteraciones y presupuesto pertenecen al runtime.
- El adaptador valida su configuración y limita destinos de red según la política de despliegue de Atlas.
- Las respuestas del proveedor se consideran datos no confiables.
- La telemetría registra request ID, turno, proveedor/modelo, duración y código de error cuando estén disponibles, sin registrar contenido sensible por defecto.
- El proveedor no puede enviar callbacks ni iniciar invocaciones fuera de la respuesta correlacionada.

## 11. Compatibilidad con el puerto textual existente

El puerto actual `LLMRequest`/`LLMResponse` y `OllamaProvider.generate()` son contratos textuales heredados. No se deben reinterpretar silenciosamente como este contrato ni ampliar con campos opcionales que mezclen los dos modelos.

Durante la transición pueden coexistir dos interfaces:

- `LLMProvider` textual heredado, utilizado por los consumidores conversacionales actuales sin autoridad de herramientas.
- Puerto estructurado de Model Runtime, con tipos y método propios para completar `ModelTurnRequest`.

La implementación decidirá nombres concretos de módulos y clases después de revisar todos los consumidores y pruebas. La coexistencia no debe crear dos cerebros ni permitir que una ruta textual ejecute capacidades. La migración y retirada del puerto heredado se harán cuando el runtime central cubra sus responsabilidades y exista validación local.

## 12. Fuera de alcance v1

- Streaming semántico y entrega de tokens parciales.
- Selección dinámica de proveedor/modelo por el modelo.
- Fallback automático entre proveedores.
- Reintentos automáticos ocultos.
- Ejecución de capacidades en el adaptador.
- Delegación entre modelos/agentes.
- Gestión de conversaciones persistentes dentro del proveedor.
- Cache semántica de decisiones.
- Negociación dinámica de capacidades no verificada.
- Formato nativo específico de Ollama, OpenAI, Anthropic u otro proveedor.
- Garantías de razonamiento, veracidad o calidad semántica del modelo.

## 13. Ejemplo conceptual de intercambio

La aplicación construye una solicitud con el turno semántico, el modelo fijado por configuración y el modo estructurado previamente verificado:

```python
request = LLMCompletionRequest(
    request_id="atlas-request-...",
    model_request=model_turn_request,
    generation=GenerationConfig(max_output_tokens=1024),
    response_mode=ResponseMode.STRUCTURED_OUTPUT,
)

completion = provider.complete(request)
decision = completion.decision
# El runtime vuelve a validar decision antes de continuar.
```

Si el modelo solicita una capacidad, el adaptador devuelve una decisión normalizada `invoke`; no ejecuta la call. El runtime valida la call y, solo entonces, la entrega al executor autorizado.

## 14. Relación con otros contratos y estado

- Contrato semántico: [`atlas-model-interaction/1`](model-interaction-atlas-model-interaction-1.md).
- Arquitectura: [runtime del asistente centrado en el modelo](../design/model-centric-assistant-runtime.md).
- Transición: [mapa formal del Model Runtime](../design/model-runtime-transition-map.md).
- Estado: [`docs/status-current.md`](../status-current.md).

Este documento define la frontera neutral. El siguiente incremento debe evaluar el protocolo real de Ollama y el modelo instalado, sin cambiar este contrato por conveniencia del proveedor. Después se podrá diseñar la implementación del adaptador y del runtime con evidencia local.
