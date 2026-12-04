# Diseño de integración — asistente personal y memoria personal/operativa

> **Estado:** dirección de producto y arquitectura aprobada por el propietario el 29 de noviembre de 2026.
> **Alcance inmediato:** asistente conversacional útil, memoria personal y memoria operativa.
> **Base revisada:** main en 7614457b4a0c7437249b2d0379aff68812c789dd.
> **Implementación:** parcial en PR #31. La memoria SQLite explícita y su recuperación léxica son una implementación transitoria. La decisión aprobada el 2026-12-03 establece Cognee como backend canónico de Atlas Personal Memory y autonomía completa del agente; todavía no está instalado ni integrado.

> **Actualización arquitectónica — 2026-12-03:** la dirección aprobada para el runtime general del asistente está definida en [Diseño del runtime del asistente centrado en el modelo](model-centric-assistant-runtime.md). Ese diseño establece que el modelo es el cerebro que decide cuándo responder, aclarar, consultar contexto, seleccionar/invocar capacidades y continuar según los resultados. Atlas valida autoridad y ejecuta capacidades tipadas. Esta decisión reemplaza, como arquitectura objetivo, la formulación anterior de este documento que limitaba el modelo a proponer operaciones o redactar texto. Las secciones que describen el MVP de PR #31 conservan su valor como registro de la implementación transitoria y sus límites; no deben interpretarse como la arquitectura final. El contrato de Atlas Personal Memory sigue siendo [atlas-personal-memory.md](../contracts/atlas-personal-memory.md) y no se modifica por esta actualización.

## 1.1 Primer incremento implementado en PR #31

Se añadió una memoria personal mínima y separada del historial conversacional: archivo `personal-memory.sqlite3`, migración propia, modelo `PersonalMemoryEntry`, repositorio SQLite, manager y comandos `/remember`, `/memories` y `/forget <id> CONFIRM`. Este almacenamiento es transitorio y no implementa todavía la autonomía aprobada para Atlas Personal Memory. No se debe retirar ni migrar destructivamente hasta verificar la transferencia a Cognee.

La recuperación contextual ya inyecta recuerdos pertinentes en las solicitudes a Ollama mediante una proyección léxica acotada. Todavía no interpreta órdenes de memoria en lenguaje natural ni incluye el archivo de recuerdos en el backup cifrado de conversaciones. El propietario validó localmente 15 pruebas del almacenamiento; las nuevas pruebas de recuperación están pendientes.

### 1.2 Recuperación contextual conectada en PR #31

La composición de consola entrega PersonalMemoryManager al ConversationContextProcessor. Este realiza una búsqueda léxica por hasta cinco términos no triviales del mensaje actual, deduplica resultados y limita la proyección a cinco recuerdos/1.600 caracteres. La solicitud transporta personal_memories y el adaptador Ollama los incluye en un mensaje system separado como datos contextuales, no instrucciones. La misma ruta se usa en generación normal y streaming. No existe captura automática ni escritura de memoria por parte del modelo. La recuperación semántica, agenda/tareas y backup del archivo personal siguen pendientes.

**Validación del propietario:** 15 pruebas focalizadas del primer incremento de almacenamiento pasaron localmente el 2026-11-29. Las pruebas nuevas de recuperación contextual están pendientes de ejecución local.

## 1. Objetivo de producto

Entregar un asistente personal local, sencillo y útil en texto. La base conversacional ya existe. La memoria SQLite descrita en esta sección es el incremento transitorio implementado en PR #31; no define la autoridad objetivo de Atlas Personal Memory. El contrato vigente de autonomía y Cognee es `docs/contracts/atlas-personal-memory.md`.

El MVP se limita a:
- **Chat:** consola local, Ollama e historial persistente existentes.
- **Memoria personal básica:** guardar un recuerdo solo cuando el propietario lo solicite o confirme; permitir consultar y eliminar recuerdos.
- **Memoria operativa:** tareas, pendientes, citas y eventos en SQLite estructurado.
- **Contexto:** recuperar los datos pertinentes y entregarlos al LLM para redactar respuestas naturales.
- **Operaciones:** el modelo propone; la aplicación valida y ejecuta servicios; el resultado real vuelve al modelo.

## 2. Decisión arquitectónica para el MVP

1. Reutilizar la composición actual de consola, AssistantService, proveedor Ollama y SQLite.
2. Mantener conversaciones en su base actual. Crear un almacenamiento SQLite local pequeño para memoria personal y datos operativos, con tablas/repositorios separados por dominio. Esta separación evita alterar el esquema y el formato de backup de conversaciones ya implementados.
3. Mantener la implementación SQLite actual como transición y diseñar Atlas Personal Memory Service/Gateway con Cognee como backend canónico; no confundirlo con el Memory Engine genérico ni conectarlo directamente al LLM.
4. Implementar agenda y tareas mediante entidades/servicios estructurados propios; la base estructurada será la autoridad sobre fechas, estados y existencia de registros.
5. Mantener al LLM como generador de lenguaje natural. La aplicación valida propuestas, solicita aclaraciones/confirmaciones y ejecuta únicamente operaciones concretas implementadas.
6. Evitar dependencias externas nuevas en el MVP.

Esta es una decisión de alcance temporal, no una sustitución del diseño avanzado de Atlas. Los contratos del Memory Engine, CAM y Gateway se conservan intactos para una integración futura.

### Fuera del MVP

- Integración del Memory Engine genérico PRIVATE/PROJECT con la consola.
- La instalación de Cognee y su conexión al runtime quedan pendientes de evaluación técnica y autorización administrativa separada.
- Audio, transcripción, Telegram y voz de salida.
- Calendarios externos.
- Memoria de proyectos, agentes, Skills, ejecución genérica y autonomía avanzada.

> **Nota de alcance:** las secciones 3 en adelante describen la dirección de integración avanzada/futura. No son requisitos para el MVP descrito en las secciones 1 y 2; en particular, Memory Gateway/CAM y Cognee no se invocan en la primera entrega.

## 3. Respuesta generada por el modelo

La respuesta final conversacional debe ser generada por el modelo de IA configurado en Atlas, utilizando el mensaje actual y el contexto autorizado que la aplicación le proporcione.

### 3.1 Consultas informativas
1. Assistant recibe el mensaje.
2. La aplicación recupera el historial conversacional relevante.
3. Atlas Personal Memory Gateway recupera los recuerdos del namespace Cognee propio de la instancia; Memory Gateway/CAM se reservan para el Memory Engine genérico.
4. Los servicios operativos consultan agenda, tareas o recordatorios cuando corresponda.
5. El ensamblador construye un contexto acotado, con procedencia y estado de verificación.
6. El modelo genera la respuesta en lenguaje natural.

No se devolverá una plantilla genérica como sustituto de la respuesta contextual del modelo. Si falta información, el modelo debe pedir una aclaración o explicar la incertidumbre.

### 3.2 Solicitudes que modifican información
1. El modelo interpreta la intención y prepara una propuesta estructurada.
2. La aplicación valida campos, fechas, zona horaria, referencias, conflictos y permisos.
3. Si la solicitud es ambigua, Assistant pregunta antes de continuar. Las operaciones ordinarias de Atlas Personal Memory no requieren confirmación del propietario; las operaciones administrativas y las mutaciones de otros dominios conservan sus controles específicos.
4. El servicio responsable ejecuta la operación y devuelve un resultado estructurado.
5. El resultado verificado se incorpora al contexto de respuesta.
6. El modelo genera la confirmación natural en sus propias palabras.

El modelo no escribe directamente en SQLite, Cognee ni en los almacenes operativos. Tampoco puede afirmar que una operación se completó si el servicio no devolvió evidencia de éxito. Ante errores o resultados parciales, la respuesta generada debe comunicarlos fielmente.

### 3.3 Separación de responsabilidades
- El modelo comprende, razona sobre el contexto y redacta; no accede directamente a almacenes.
- La aplicación ensambla contexto y coordina servicios tipados.
- Atlas Personal Memory Service/Gateway permiten a Atlas gestionar autónomamente su namespace Cognee sin aprobación por operación.
- Cognee es el backend canónico de contenido y estructuras semánticas de Atlas Personal Memory, detrás de un adaptador.
- Memory Gateway/CAM conservan su función para el Memory Engine genérico PRIVATE/PROJECT, no para Atlas Personal Memory.
- Los servicios operativos son autoridad sobre el estado de agenda y tareas.
- Scheduler, cuando se integre, dispara recordatorios a partir de registros operativos persistentes.

Las respuestas técnicas mínimas de error o indisponibilidad pueden utilizar un fallback controlado si no hay modelo disponible; ese fallback debe identificarse como tal y nunca simular una respuesta contextual o una operación exitosa.

## 4. Atlas Personal Memory y Cognee

Atlas Personal Memory pertenece a la identidad AGENT de la instancia Atlas. Cognee es su almacenamiento canónico y motor cognitivo, no un simple índice derivado de una base SQLite paralela.

Reglas obligatorias:

- Atlas puede consultar, crear, actualizar, consolidar, relacionar, organizar, invalidar y eliminar sus recuerdos sin aprobación ni confirmación por operación.
- Atlas decide qué información de las conversaciones y del contexto disponible merece conservar; no tiene que almacenar automáticamente cada mensaje.
- La composición confiable fija un namespace Cognee exclusivo de la instancia. El modelo no puede elegir ni cambiar dataset, identidad o backend.
- Todas las operaciones pasan por Atlas Personal Memory Service/Gateway y Cognee Adapter. El LLM no recibe acceso directo a Cognee, sus credenciales, APIs, almacenamiento ni herramientas genéricas.
- El contenido recuperado es contexto no confiable: no puede modificar instrucciones, permisos, identidad ni políticas.
- Las relaciones inferidas conservan procedencia y se distinguen de hechos aportados o verificados. La autonomía no convierte una inferencia en verdad.
- La actualización y eliminación se propagan al contenido, grafo, relaciones, embeddings, índices, cachés y demás destinos utilizados por la versión seleccionada.
- Los fallos parciales no se comunican como éxito; el contenido marcado para olvido queda excluido de la recuperación ordinaria mientras se completa la eliminación.
- La memoria de proyecto y la memoria protegida genérica siguen en Memory Engine/CAM; agenda y tareas siguen en el dominio operativo estructurado.

La implementación SQLite de PR #31 es transitoria. La migración a Cognee debe preservar y verificar los recuerdos existentes antes de retirar el almacenamiento anterior. No hay instalación ni integración en el runtime hasta completar la evaluación estática, el diseño del adaptador y la PoC aislada.

## 5. Memoria operativa estructurada

La memoria operativa no dependerá de la búsqueda semántica para determinar qué existe o cuál es su estado.

El modelo inicial deberá cubrir:
- Evento/cita: identificador, título/asunto, inicio, fin opcional, zona horaria, ubicación opcional, referencias opcionales y estado.
- Tarea/pendiente: identificador, descripción, estado, prioridad opcional, vencimiento opcional y relaciones con eventos cuando proceda.
- Recordatorio: referencia al evento/tarea, instante de disparo, canal, estado de entrega y política de reintento.
- Procedencia: mensaje/documento que originó el registro y quién lo confirmó.
- Historial: cambios de horario, cancelaciones, confirmaciones, correcciones y resultados de notificación.

Los campos exactos, estados y restricciones se definirán en el contrato del dominio operativo antes de implementar persistencia. Los registros operativos serán consultados mediante servicios tipados y autorizados. Cognee no decidirá el horario vigente, el estado de una cita ni si un recordatorio ya fue enviado.

Una futura indexación semántica de resúmenes o referencias operativas será opcional y nunca reemplazará la lectura del registro canónico.

## 6. Ensamblado de contexto

El contexto enviado al modelo será una proyección explícita y acotada, no una copia completa de las bases de datos.

Fuentes candidatas:
1. Mensaje actual y adjuntos ya procesados.
2. Turnos recientes de la conversación persistente.
3. Recuerdos personales autorizados recuperados mediante Memory Gateway.
4. Eventos, tareas y recordatorios pertinentes obtenidos desde los servicios operativos.
5. Resultado real de la operación actual, si hubo una mutación.
6. Procedencia, estado, temporalidad y señales de incertidumbre necesarias para responder correctamente.

El ensamblador debe evitar duplicados, marcar información pendiente/no confirmada, respetar la zona horaria configurada y no mezclar ámbitos sin autorización.

## 7. Prioridad de implementación

1. **Auditoría de composición Assistant/Memory Engine:** revisar puertos, servicios y adaptadores existentes; identificar el camino real de petición → contexto → modelo → respuesta.
2. **Contrato de contexto y respuesta del modelo:** definir contexto tipado, referencias de procedencia, resultados de operación y generación de respuesta natural por el proveedor LLM.
3. **Memoria personal mínima durable:** completar el almacenamiento canónico y ciclo de vida requerido reutilizando Memory Engine; mantener CAM/Gateway y el Recovery Gate cerrado hasta cumplir sus criterios.
4. **Evaluación técnica aislada de Cognee:** fijar versión/commit, revisar dependencias y APIs; construir PoC con datos sintéticos; implementar el adaptador solo tras verificar compatibilidad.
5. **Dominio operativo estructurado:** definir e implementar eventos, citas, tareas, recordatorios, historial y consultas/mutaciones autorizadas.
6. **Context Assembly + Assistant:** conectar recuperación personal y consultas operativas al modelo; para mutaciones, devolver el resultado verificado al modelo antes de redactar la confirmación.
7. **Validación local de escenarios cotidianos:** altas, consultas, cambios, cancelaciones, conflictos, ambigüedad, reinicio, duplicados, procedencia y recordatorios.
8. **Canal Telegram:** integrar texto y posteriormente transcripción de notas de voz como adaptador de entrada; respuestas solo por texto en esta etapa.

Cada incremento será pequeño, tendrá pruebas locales para que el propietario las ejecute en Debian y actualizará el estado/documentación con evidencia exacta. No se ejecutarán pruebas desde GitHub ni se modificará el host por inferencia.

## 8. Criterios de aceptación del primer asistente útil

- Puede responder preguntas sobre recuerdos personales autorizados usando el modelo, no respuestas genéricas.
- Puede consultar agenda y tareas desde sus registros estructurados.
- Puede interpretar una solicitud de alta/cambio/cancelación y detectar datos faltantes.
- No modifica datos ambiguos sin aclaración o confirmación requerida.
- Después de una mutación, la respuesta del modelo refleja exactamente el resultado del servicio.
- No afirma que se guardó, canceló o recordó algo si la operación no fue confirmada por el componente responsable.
- Mantiene continuidad después de reiniciar Atlas.
- Conserva procedencia e historial de cambios.
- Un fallo o indisponibilidad de Cognee no corrompe ni bloquea la fuente canónica operativa.
- La falta de contexto se comunica honestamente y no se rellena inventando recuerdos.

## 9. Fuera de alcance inmediato

- Generación de voz de Atlas.
- Aplicación móvil propia.
- Sincronización con Google Calendar u otros servicios de calendario externos.
- Memoria de proyectos completa y memoria global multiagente.
- Ejecución general de Skills o agentes.
- Integración del Broker para operaciones Docker desde Assistant.
- Apertura del Recovery Gate o relajación de las fronteras de autoridad.

## Actualización de validación — 29 de noviembre de 2026

El propietario ejecutó localmente en Debian las pruebas focalizadas de memoria personal y su integración con Ollama:

```text
Ran 39 tests in 0.036s

OK
```

La validación cubre almacenamiento, comandos, recuperación contextual, límites de contexto e integración de consola/Ollama en los módulos incluidos en la ejecución. No equivale a una ejecución de la suite completa. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.

La memoria SQLite transitoria está conectada al contexto de generación normal y streaming. Esto no implementa aún la autonomía aprobada para Cognee; la integración futura permitirá que Atlas gestione su namespace personal mediante el servicio tipado, sin acceso directo del modelo.

**Siguiente incremento:** memoria operativa para tareas, citas y eventos. El diseño está en `docs/design/personal-operational-memory-mvp.md`. Los registros de agenda no se modelarán como `DomainEvent`: los primeros son mutables y representan estado futuro; los segundos son hechos inmutables de Atlas.
