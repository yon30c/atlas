# Diseño MVP — memoria operativa personal

> **Estado:** diseño de implementación para el MVP local.
> **Fecha:** 29 de noviembre de 2026.
> **Alcance:** tareas, citas y eventos personales gestionados por Atlas en SQLite local.
> **Fuera de alcance:** Scheduler, notificaciones automáticas, calendarios externos, recurrencias, asistentes/agentes y ejecución arbitraria.

## 1. Distinción de dominio

Los registros de este documento no son `DomainEvent` de `docs/contracts/events.md`.

- Un **registro operativo** representa algo que el propietario quiere hacer o que está programado para ocurrir. Puede cambiar, completarse o cancelarse.
- Un **DomainEvent** representa un hecho ocurrido dentro de Atlas o una fuente observada. Es inmutable y append-only.

Una cita futura no se registra como evento de auditoría. Su creación, cambio de horario y cancelación podrán producir eventos de dominio en el futuro, pero el registro operativo conserva el estado vigente.

## 2. Alcance de la primera versión

Se utilizarán dos tipos de registro:

- `task`: pendiente que puede completarse o cancelarse y puede tener vencimiento opcional.
- `event`: cita o evento con inicio obligatorio, fin opcional y ubicación opcional.

No se implementará todavía una entidad de recordatorio ni un proceso en segundo plano. Atlas podrá consultar y mostrar próximos eventos, pero no prometerá notificaciones.

## 3. Modelo persistido

Una tabla SQLite `operational_entries` con estos campos:

| Campo | Tipo | Regla |
|---|---|---|
| `entry_id` | TEXT | UUID canónico, clave primaria. |
| `kind` | TEXT | `task` o `event`. |
| `title` | TEXT | Obligatorio, 1–200 caracteres. |
| `description` | TEXT | Opcional, máximo 2.000 caracteres. |
| `status` | TEXT | `open`, `completed` o `cancelled`. |
| `starts_at` | TEXT | ISO-8601 con offset; obligatorio para `event`, nulo para `task`. |
| `ends_at` | TEXT | ISO-8601 con offset; opcional para `event`, nunca anterior a `starts_at`. |
| `due_at` | TEXT | ISO-8601 con offset; opcional para `task`, nulo para `event`. |
| `location` | TEXT | Opcional, máximo 300 caracteres; aplicable a `event`. |
| `created_at` | TEXT | Instante UTC generado por Atlas. |
| `updated_at` | TEXT | Instante UTC generado por Atlas. |

Las fechas de entrada deben incluir zona u offset explícito. Atlas no asumirá una zona horaria cuando el usuario proporcione una hora ambigua. El valor se conserva como instante y se normaliza a UTC para ordenar/consultar; la presentación podrá mostrar la zona local en una fase posterior.

Las reglas de tipo se validan tanto en el modelo de dominio como en la frontera de persistencia. No se aceptan combinaciones incompatibles (por ejemplo, un evento sin inicio o una tarea con `starts_at`).

## 4. Operaciones del MVP

- Crear tarea.
- Listar tareas abiertas o todas.
- Completar tarea.
- Cancelar tarea.
- Crear cita/evento con inicio, fin opcional y ubicación opcional.
- Listar próximos eventos y todos los eventos.
- Reprogramar un evento.
- Cancelar un evento.

La eliminación física no será una operación normal: se conserva el registro con estado `cancelled`. Los cambios actualizan `updated_at`; el historial completo de cambios queda fuera de esta primera versión.

## 5. Interfaz inicial

La primera entrega tendrá comandos explícitos para poder validar el almacenamiento antes de delegar interpretación al LLM:

- `/task add <título>`
- `/tasks [all]`
- `/task done <id>`
- `/task cancel <id>`
- `/event add <inicio-ISO-8601> | <título> | [ubicación]`
- `/events [all]`
- `/event cancel <id>`

Las operaciones de reprogramación se añadirán cuando la validación de fechas y el formato de entrada estén probados. Los comandos no aceptarán SQL ni nombres de operación arbitrarios.

## 6. Composición y almacenamiento

- Reutilizar la instancia local de `SQLiteDatabase` ya creada para el archivo `personal-memory.sqlite3`, con una migración propia y tabla separada.
- Mantener la base de conversaciones y su esquema/backup sin cambios.
- Mantener repositorio y manager operativos separados de `PersonalMemoryManager`.
- El modelo LLM no recibe acceso directo al repositorio ni a SQL.
- La consulta estructurada es la fuente de verdad para estado y horarios; la recuperación léxica de recuerdos personales no determina el estado de una tarea o cita.

El backup cifrado actual no incluye este archivo. Hasta implementar backup de memoria personal/operativa, no debe ser la única copia de información crítica.

## 7. Integración futura con Ollama

Después de validar las operaciones explícitas:

1. El LLM podrá proponer una intención estructurada y campos.
2. Atlas validará tipo, campos, fechas y ambigüedades.
3. Atlas pedirá aclaración cuando falte información esencial.
4. La aplicación ejecutará únicamente un caso de uso concreto.
5. El resultado devuelto por el manager se incorporará al contexto del LLM.
6. El LLM redactará la confirmación; no podrá afirmar éxito si el servicio no lo confirmó.

No se habilita function calling genérico, SQL generado por el modelo ni ejecución de comandos.

## 8. Criterios de aceptación

- Persistencia tras reiniciar/reabrir el repositorio.
- Separación de tareas y eventos.
- Validación de títulos, estados, fechas y combinaciones de campos.
- Rechazo de fechas sin zona u offset.
- Orden temporal correcto en consultas.
- Completar/cancelar solo modifica el registro solicitado.
- Una cita cancelada no aparece en la lista de próximos eventos.
- Ninguna operación se reporta como exitosa si SQLite falla.
- Pruebas locales ejecutadas por el propietario en Debian.
- Documentación distingue implementación, validación pendiente y capacidades aún no conectadas al LLM.

**Fin del diseño MVP.**

## Estado de implementación — 2026-11-29

La primera versión del diseño está implementada en PR #31 mediante `OperationalEntry`, `OperationalMemoryManager`, `SQLiteOperationalEntryRepository` y `OperationalMemoryConsoleCommands`. Se agregó la migración V2 en el mismo historial SQLite de memoria personal.

Comandos disponibles: `/task add`, `/tasks [all]`, `/task done`, `/task cancel`, `/event add`, `/events [all]`, `/event move`, `/event cancel`.

La interfaz de consola valida fechas con offset explícito y el listado normal de eventos solo muestra eventos abiertos desde el instante actual. Los comandos son explícitos; no existe todavía interpretación natural, notificaciones ni recurrencias. La prueba nueva está pendiente de ejecución local.


## Integración natural limitada — 2026-11-29

La rama PR #31 incorpora una primera integración con Ollama sin concederle acceso al almacenamiento:

- OllamaOperationalIntentInterpreter solicita un JSON con esquema cerrado y catálogo fijo: none, clarification, create_task, create_event, list_tasks, list_events.
- OperationalIntent rechaza acciones desconocidas, claves adicionales/duplicadas, campos no aplicables y eventos sin zona/offset.
- Para crear un evento, la fecha ISO-8601 con offset debe aparecer literalmente en el mensaje original; esto impide que el modelo invente o normalice una fecha no proporcionada.
- ConsoleOperationalAssistant consulta tareas abiertas y próximos eventos. Para crear tarea/evento presenta una propuesta y espera «sí»; «no» la descarta. No se escribe antes de la confirmación.
- Mensajes sin indicios de agenda/tareas omiten la clasificación adicional y siguen al chat normal.
- La interfaz natural admite consultas read-only por día relativo y semana ISO, y creación de tareas/eventos mediante propuesta y confirmación. El flujo natural permite completar y cancelar tareas por título literal, coincidencia exacta y confirmación; ambas capacidades tienen validación local comunicada. La reprogramación natural de eventos se añadió en el incremento posterior y está pendiente de validación local. Cancelar eventos y borrar registros siguen disponibles solo mediante comandos explícitos. La creación de tareas admite vencimiento opcional absoluto o relativo. Los comandos explícitos existentes siguen disponibles.

La clasificación no es autorización. El modelo no recibe repositorios, SQL ni herramientas; el manager de Atlas ejecuta únicamente operaciones concretas después de validar la propuesta y recibir confirmación. Los eventos y vencimientos relativos usan una política explícita basada en ATLAS_TIMEZONE; las tareas sin hora vencen a las 23:59 locales.

**Validación:** el propietario informó 50 pruebas OK para el incremento previo de memoria operativa. Las pruebas nuevas de esta integración quedan pendientes de ejecución local en Debian.


## Resolución determinista de fechas relativas — 2026-11-29

La primera gramática natural de eventos admite:
- hoy, mañana y pasado mañana.
- Días de semana: el lunes ... el domingo (se elige la próxima ocurrencia; si hoy coincide pero la hora ya pasó, se usa la semana siguiente).
- Hora explícita: a las nueve, a las 15:30, a las 3 de la tarde, a las 8 de la noche y formatos AM/PM.

ATLAS_TIMEZONE debe contener una zona IANA válida, por ejemplo America/Santo_Domingo. No se infiere desde el sistema ni desde el modelo. El reloj UTC de Atlas se convierte a la zona configurada y el resolvedor calcula el instante local.

El intérprete solo extrae una time_expression que debe aparecer literalmente en el mensaje original. OperationalIntent valida esa literalidad. RelativeDateTimeResolver resuelve fecha/hora de forma determinista; el preview muestra fecha, offset y zona antes de solicitar confirmación. El instante resuelto queda guardado como parte de la propuesta pendiente, por lo que no cambia entre la pregunta y la respuesta afirmativa.

Las horas locales inexistentes o ambiguas por cambios DST se rechazan. El usuario puede proporcionar ISO-8601 con offset explícito. Sin ATLAS_TIMEZONE, la operación relativa falla de forma cerrada. Los vencimientos relativos de tareas comparten ATLAS_TIMEZONE y RelativeDateTimeResolver. Si el mensaje solo incluye día relativo, el vencimiento se fija a las 23:59 locales; si incluye hora explícita, se conserva. Las consultas naturales admiten filtros por día relativo concreto y por semana ISO («esta semana», «la próxima semana», «la proxima semana», «la semana que viene»). Los intervalos se calculan en ATLAS_TIMEZONE como [medianoche local, siguiente medianoche) para días y [lunes 00:00, lunes siguiente 00:00) para semanas. Rangos arbitrarios y filtros por hora siguen sin soportarse.

**Validación:** el propietario reportó 79 pruebas OK para el incremento anterior. Las nuevas pruebas de test_relative_datetime, intención, asistente y composición CLI quedan pendientes de ejecución local en Debian.


## Vencimientos naturales de tareas — 2026-11-29

El contrato `OperationalIntent` añade `due_at` para vencimientos ISO-8601 con offset y reutiliza `time_expression` para expresiones relativas literales de tareas. El intérprete nunca calcula el vencimiento: solo copia el texto original. `RelativeDateTimeResolver.resolve_due_date` resuelve la fecha usando `ATLAS_TIMEZONE`.

Política de fecha:
- «mañana», «el viernes» y otras expresiones de día sin hora vencen a las 23:59 de ese día en la zona configurada.
- Si el usuario incluye una hora explícita, esa hora se conserva.
- Una fecha absoluta debe incluir offset explícito y aparecer literalmente en el mensaje.
- La zona horaria no se infiere. Sin configuración, no se presenta propuesta con vencimiento relativo.
- La propuesta muestra el vencimiento resuelto y espera confirmación explícita; el instante queda fijado mientras la propuesta está pendiente.

El almacenamiento ya disponía de `due_at` en `OperationalEntry` y SQLite, por lo que este incremento no requiere migración. No incorpora scheduler, notificaciones, recurrencias ni filtros por hora o periodos amplios.

El propietario reportó 121 pruebas — OK en Debian, validando fechas relativas de eventos, vencimientos de tareas y consultas naturales por día.


## Incremento PR #31 — consultas naturales por semana (2026-11-29)

Se amplía la consulta natural de agenda con periodos semanales, manteniendo el contrato cerrado y el acceso de solo lectura.

- Expresiones admitidas: «esta semana», «la próxima semana», «la proxima semana» y «la semana que viene».
- Las semanas siguen calendario ISO: comienzan el lunes a las 00:00 locales y terminan el lunes siguiente a las 00:00 (límite superior exclusivo).
- «Esta semana» incluye la semana calendario actual completa, incluso los días anteriores al momento de consulta; «la próxima semana» comienza el lunes siguiente.
- Se usa ATLAS_TIMEZONE y el intervalo se pasa al manager/repositorio existente. Tareas filtran por due_at; eventos por starts_at; solo registros abiertos.
- El modelo debe copiar literalmente la expresión completa; no calcula fechas ni obtiene acceso a SQLite. Periodos no admitidos y rangos arbitrarios siguen requiriendo aclaración.
- Los resultados se describen como correspondientes al periodo consultado, no a un único día.

Implementación y pruebas añadidas en código; el propietario reportó **127 pruebas — OK** en Debian el 29-11-2026. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Cancelación natural de tareas — 2026-11-29

Se incorpora `cancel_task` al catálogo cerrado de intenciones. El intérprete copia un título literal del mensaje original y no genera IDs. Atlas consulta exclusivamente tareas abiertas y exige una coincidencia exacta y única; cero coincidencias, títulos duplicados o un conjunto de resultados demasiado grande no producen cambios.

Con una coincidencia única, Atlas muestra título e ID y solicita confirmación explícita. «No» descarta la propuesta. «Sí» llama a `OperationalMemoryManager.cancel_open_task(entry_id)`, que vuelve a validar el tipo `task` y el estado `open` antes de actualizar a `cancelled`. Así se rechaza una tarea que haya cambiado de estado mientras esperaba confirmación.

No se extiende la operación a eventos, borrado físico ni reprogramación. Ollama no accede a SQLite ni decide identificadores.

**Validación local comunicada por el propietario (2026-11-29):** 59 pruebas de `test_operational_*.py` y 14 de `test_local_console_composition.py`, ambas con `OK` en Debian. Las 133 pruebas OK anteriores corresponden al incremento de finalización natural.



Se añade `complete_task` al catálogo cerrado de intenciones. El intérprete debe copiar un título que aparezca literalmente en el mensaje original. Atlas consulta tareas abiertas y acepta solo una coincidencia exacta y única; no realiza coincidencias parciales ni fuzzy matching. Si no encuentra la tarea o hay duplicados, informa y remite a `/tasks` y `/task done <id>`.

Con una coincidencia única, Atlas muestra título e ID y solicita confirmación. Solo «sí» llama a `OperationalMemoryManager.complete_task`, que valida de nuevo que el registro sea una tarea abierta. «No» descarta la propuesta. El ID se conserva en el estado pendiente de la aplicación; Ollama nunca lo inventa ni accede al repositorio.

**Estado:** implementación y pruebas añadidas en PR #31; el propietario reportó 133 pruebas — OK en Debian el 29-11-2026.


## Incremento PR #31 — reprogramación natural de eventos (2026-11-29)

Se incorpora la acción cerrada `reschedule_event` al contrato de intención natural, sin ampliar el número ni la forma de los campos JSON. El modelo debe copiar literalmente el título del evento y exactamente una nueva fecha: `starts_at` ISO-8601 con offset explícito o `time_expression` relativa literal. Atlas resuelve la fecha relativa mediante `RelativeDateTimeResolver` y `ATLAS_TIMEZONE`; el modelo no calcula fechas ni genera identificadores.

Atlas consulta únicamente eventos abiertos, exige una coincidencia exacta y única por título y rechaza ausencia, duplicados o un conjunto demasiado grande. El preview muestra el inicio actual, el nuevo inicio y el ID. La propuesta queda pendiente de «sí»/«no»; solo «sí» llama al caso de uso existente `OperationalMemoryManager.reschedule_event`, que vuelve a comprobar tipo y estado abierto. «No» descarta sin escribir. Los comandos explícitos `/event move <id> <inicio-ISO-8601-con-offset>` se conservan.

No se habilita cancelar eventos naturalmente, borrar registros, cambiar título/ubicación/duración, ni reprogramación ambigua o por coincidencia parcial. No se añade migración ni dependencia.

**Estado:** implementación y pruebas focalizadas añadidas en la rama del PR #31; pendiente de ejecución y validación local por el propietario en Debian. No se ejecutaron pruebas, compilaciones ni workflows desde GitHub.


## Continuidad de consultas semanales y respuestas naturales — 2026-11-29

La consulta de semanas ya no depende exclusivamente de la extracción del LLM:

- Para preguntas explícitas que mencionan eventos/citas o tareas/pendientes junto con una expresión semanal admitida, `ConsoleOperationalAssistant` construye una intención read-only local. La expresión temporal se captura literalmente del mensaje y se entrega al resolvedor existente; no se amplía la gramática temporal ni se calculan fechas en el modelo.
- La instancia conserva el último tipo de consulta (`list_events` o `list_tasks`) para interpretar seguimientos breves como «¿Y para la próxima semana?». El contexto dura únicamente mientras viva la instancia, se limpia ante mensajes no relacionados o intenciones distintas y no representa memoria persistente ni autorización.

### Redacción de resultados de eventos

`OllamaOperationalResponseFormatter` recibe solo la pregunta, el periodo y una proyección de los eventos que Atlas ya recuperó: título, fecha/hora local y ubicación. No tiene acceso al manager, repositorio, SQL ni herramientas. Su prompt exige ceñirse a esos hechos, no inventar información y no mostrar IDs ni timestamps UTC.

La aplicación convierte las horas a `ATLAS_TIMEZONE` antes de enviarlas al redactor. Sin zona configurada, se conserva una presentación UTC explícita. Si Ollama falla o no devuelve texto válido, se usa un fallback determinista natural construido desde los mismos datos.

La redacción no cambia el resultado de la consulta ni concede autoridad. La lectura sigue siendo read-only; las escrituras mantienen su flujo existente de preview, confirmación explícita y manager.

**Validación:** se añadieron pruebas unitarias para el reconocimiento determinista de semanas, continuidad de seguimiento, presentación local y formateador Ollama. Pendiente de ejecución por el propietario en Debian; no se ejecutaron pruebas ni workflows desde GitHub.

### Perspectiva del asistente al informar sobre la agenda — 2026-11-29

Los eventos, citas y tareas consultados por Atlas son compromisos del usuario, no del asistente. El formateador natural debe dirigirse al usuario en segunda persona o usar una formulación impersonal clara; no debe decir que Atlas «tiene» o «no tiene» tareas/eventos propios. Esta instrucción define el referente semántico, no una plantilla de respuesta. Gemma conserva libertad para variar la redacción y reconocer repeticiones, mientras Atlas conserva autoridad exclusiva sobre los hechos recuperados y las operaciones.

El formateador solicita hasta 384 tokens (`max_tokens=384`, traducido por el adaptador Ollama a `num_predict=384`). Si `LLMResponse.finish_reason` es `length`, no acepta el texto generado porque puede estar incompleto y devuelve `None` para que la capa superior use el fallback determinista basado en los hechos verificados. Los finales normales como `stop` se conservan.

**Validación local comunicada por el propietario (2026-11-29):** `test_ollama_operational_response.py` ejecutó 7 pruebas — `OK` en Debian, incluyendo perspectiva, límite de tokens y manejo de `length`/`stop`. La comprobación manual con Gemma y la configuración nueva queda pendiente.
