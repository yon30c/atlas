# Diseño de integración — asistente personal y memoria personal/operativa

> **Estado:** dirección de producto y arquitectura aprobada por el propietario el 29 de noviembre de 2026.
> **Alcance inmediato:** asistente conversacional útil, memoria personal y memoria operativa.
> **Base revisada:** main en 7614457b4a0c7437249b2d0379aff68812c789dd.
> **Implementación:** pendiente. Este documento registra decisiones y prioridad; no afirma que Cognee esté instalado ni que los flujos estén integrados.

## 1. Objetivo de producto

Convertir la experiencia conversacional local existente en un asistente personal que mantenga continuidad, comprenda mensajes naturales y organice información cotidiana.

El usuario debe poder conversar sin comandos obligatorios, escribir mensajes y, en una etapa posterior del canal de entrada, enviar notas de voz o archivos de audio para transcripción y comprensión. En esta etapa Atlas responde por texto. La generación de voz de Atlas queda fuera de alcance.

El objetivo inicial se concentra en dos dominios:
- **Memoria personal:** preferencias, rutinas, contexto personal y hechos útiles que el propietario decida conservar.
- **Memoria operativa:** citas, eventos, agenda, tareas, pendientes, recordatorios y su historial de cambios.

La memoria de proyectos, agentes, Skills y automatización general no se amplían en este incremento.

## 2. Decisión arquitectónica aprobada

Se aprueba mantener separadas estas responsabilidades:
1. **Memory Engine de Atlas** conserva el dominio, propiedad, scopes, clasificación, procedencia, versiones, propuestas, autorización, auditoría y ciclo de vida de los recuerdos personales.
2. **Cognee** se utilizará detrás de un adaptador Atlas para capacidades cognitivas seleccionadas: ingesta/procesamiento, extracción de entidades y relaciones, grafo y recuperación semántica. Cognee no será autoridad ni fuente canónica de permisos o estados.
3. **Memoria operativa** tendrá almacenamiento estructurado propio y servicios de dominio para eventos, citas, tareas, pendientes y recordatorios. Este almacenamiento es la fuente de verdad de sus estados y fechas.
4. **Atlas Assistant** coordina el flujo, consulta contexto autorizado, solicita operaciones a servicios y utiliza el modelo generativo para producir las respuestas conversacionales.
5. **El modelo de IA** redacta la respuesta natural que recibe el usuario. No se sustituirá esa respuesta por mensajes genéricos predefinidos cuando el modelo esté disponible.

Esta aprobación selecciona la estrategia Cognee + adaptador, pero no aprueba una versión concreta, instalación en el host, despliegue ni ejecución de código externo sin la revisión estática y la PoC aislada descritas en el documento de evaluación de Cognee.

## 3. Respuesta generada por el modelo

La respuesta final conversacional debe ser generada por el modelo de IA configurado en Atlas, utilizando el mensaje actual y el contexto autorizado que la aplicación le proporcione.

### 3.1 Consultas informativas
1. Assistant recibe el mensaje.
2. La aplicación recupera el historial conversacional relevante.
3. Memory Gateway recupera recuerdos personales autorizados.
4. Los servicios operativos consultan agenda, tareas o recordatorios cuando corresponda.
5. El ensamblador construye un contexto acotado, con procedencia y estado de verificación.
6. El modelo genera la respuesta en lenguaje natural.

No se devolverá una plantilla genérica como sustituto de la respuesta contextual del modelo. Si falta información, el modelo debe pedir una aclaración o explicar la incertidumbre.

### 3.2 Solicitudes que modifican información
1. El modelo interpreta la intención y prepara una propuesta estructurada.
2. La aplicación valida campos, fechas, zona horaria, referencias, conflictos y permisos.
3. Si la solicitud es ambigua o requiere decisión del propietario, Assistant pregunta antes de continuar.
4. El servicio responsable ejecuta la operación y devuelve un resultado estructurado.
5. El resultado verificado se incorpora al contexto de respuesta.
6. El modelo genera la confirmación natural en sus propias palabras.

El modelo no escribe directamente en SQLite, Cognee ni en los almacenes operativos. Tampoco puede afirmar que una operación se completó si el servicio no devolvió evidencia de éxito. Ante errores o resultados parciales, la respuesta generada debe comunicarlos fielmente.

### 3.3 Separación de responsabilidades
- El modelo comprende, razona sobre el contexto y redacta.
- La aplicación ensambla contexto, valida propuestas y coordina servicios.
- Memory Gateway/CAM autorizan las operaciones de memoria protegida.
- Memory Engine conserva el ciclo de vida canónico de recuerdos personales.
- Cognee aporta capacidades semánticas derivadas y recuperables.
- Los servicios operativos son autoridad sobre el estado de agenda y tareas.
- Scheduler, cuando se integre, dispara recordatorios a partir de registros operativos persistentes.

Las respuestas técnicas mínimas de error o indisponibilidad pueden utilizar un fallback controlado si no hay modelo disponible; ese fallback debe identificarse como tal y nunca simular una respuesta contextual o una operación exitosa.

## 4. Memoria personal y Cognee

La memoria personal seguirá siendo propiedad canónica de Atlas. Cada recuerdo deberá conservar, según los contratos vigentes, propietario, scope, clasificación, procedencia, estado, versión y fechas relevantes.

Cognee actuará como índice/capa cognitiva derivada. Sus nodos, relaciones, embeddings y resultados de búsqueda deben poder vincularse a identificadores opacos de Atlas y reconstruirse o invalidarse desde los registros canónicos.

Reglas:
- Toda lectura de recuerdos pasa por Memory Gateway y CAM.
- La recuperación semántica no concede permisos.
- El scope autorizado se limita antes de recuperar y cada referencia devuelta se revalida antes de exponer contenido al modelo.
- Las relaciones inferidas conservan método, evidencia y confianza; no se convierten silenciosamente en hechos confirmados.
- Actualizar, invalidar u olvidar una memoria debe propagar el cambio al índice Cognee y permitir verificarlo.
- No se envía a Cognee más contenido del necesario para la capacidad aprobada.
- Cognee puede sustituirse sin cambiar el dominio ni los contratos de Atlas.

La política exacta de captura automática, aprobación y retención de recuerdos personales permanece pendiente de una decisión específica. No se debe asumir que todo mensaje de conversación se convierte automáticamente en memoria aprobada.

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
