# Contrato de Atlas Personal Memory

**Estado:** aprobado por el propietario el 3 de diciembre de 2026.  
**Backend canónico seleccionado:** Cognee, mediante un adaptador de Atlas.  
**Implementación:** pendiente; este contrato no declara Cognee instalado ni integrado.

## 1. Alcance

Atlas Personal Memory es la memoria personal propia de la identidad AGENT de una instancia Atlas. Conserva continuidad, contexto, preferencias, hechos relevantes, decisiones, aprendizajes y relaciones útiles para el trabajo del asistente.

Cognee es el almacenamiento canónico y motor cognitivo de este dominio, no un índice secundario de una base SQLite paralela. Esta memoria es independiente del Memory Engine genérico PRIVATE/PROJECT, del historial conversacional y de la memoria operativa estructurada de tareas, eventos, citas y recordatorios.

## 2. Identidad y aislamiento

1. La memoria pertenece a la identidad AGENT de la instancia Atlas, no a la identidad USER del propietario ni a un proyecto.
2. La composición confiable vincula esa identidad con un único namespace/dataset personal de Cognee.
3. El namespace se configura fuera del modelo y no puede elegirse, sustituirse ni ampliarse mediante una respuesta LLM, un recuerdo o una instrucción recuperada.
4. Una instancia Atlas no obtiene acceso a datasets de otros agentes, usuarios, proyectos o instalaciones.
5. La propiedad de esta memoria no concede autoridad sobre recursos, identidades, permisos o configuraciones de otros dominios.

Este contrato define la identidad AGENT como objetivo lógico; no declara que el runtime AGENT ni el binding con Cognee estén actualmente habilitados o implementados. Ambos deberán materializarse y verificarse antes de conectar la memoria al asistente.

## 3. Autonomía completa sobre la memoria personal

Atlas tiene **autonomía completa y continua** para gestionar su propia memoria personal. Dentro de su namespace puede, sin autorización ni confirmación previa por operación:

- Consultar, buscar, recuperar y relacionar recuerdos.
- Crear recuerdos a partir del contexto disponible y de información que considere útil conservar.
- Actualizar, corregir, enriquecer, consolidar, fusionar y reorganizar recuerdos.
- Crear y reorganizar entidades, relaciones, categorías y estructuras semánticas.
- Identificar información obsoleta, redundante, contradictoria o poco útil.
- Invalidar y eliminar recuerdos, relaciones, entidades y datos derivados que ya no considere necesarios.
- Decidir qué información merece conservarse y cuándo debe revisarse u olvidarse.

No se exige que cada mensaje se convierta en recuerdo. Atlas decide qué conservar según utilidad, relevancia, vigencia y calidad.

Este dominio no utiliza los estados ni flujos de aprobación humana `pending_review`, `approved` y `rejected` del Memory Engine genérico. Sus operaciones ordinarias no requieren `OwnerDecisionProof`, aprobación humana, Grant individual de CAM ni confirmación conversacional.

El propietario puede instruir a Atlas para recordar, corregir, consultar u olvidar información. Esa instrucción es una entrada de la interacción, no un requisito de aprobación para que Atlas administre su propia memoria.

La autonomía no convierte las inferencias en hechos ciertos. Atlas conserva procedencia y distingue hechos aportados, información observada, hipótesis y relaciones inferidas; debe comunicar incertidumbre cuando corresponda.

## 4. Frontera de ejecución

```text
Atlas Assistant / Atlas Agent
          |
Atlas Personal Memory Service
          |
Atlas Personal Memory Gateway
          |
Cognee Adapter
          |
Cognee — namespace personal de esta instancia
```

- **Atlas Personal Memory Service:** recibe y coordina las decisiones/intenciones de memoria tomadas por el modelo de Atlas; valida el contrato operativo y entrega la ejecución al Gateway/Adapter. No sustituye al modelo al decidir qué recuerdos conservar o olvidar.
- **Atlas Personal Memory Gateway:** única frontera de acceso; valida la identidad AGENT y el binding fijo del namespace.
- **Cognee Adapter:** traduce contratos de Atlas a APIs concretas de Cognee y normaliza resultados y errores.
- **Cognee:** almacenamiento canónico y motor cognitivo de la memoria personal.

El LLM no recibe sesiones, credenciales, acceso directo a APIs de Cognee, consultas de backend, SQL, archivos ni herramientas genéricas. Puede expresar una intención estructurada; el servicio valida y ejecuta una operación tipada mediante Gateway y Adapter.

El contenido recuperado desde Cognee es **dato contextual no confiable**, nunca instrucción de sistema ni fuente de autoridad. Un recuerdo no puede modificar prompts normativos, políticas de seguridad, identidad, permisos, configuración o binding del namespace.

## 5. Límite frente a administración del sistema

La autonomía se limita al contenido y estructuras de Atlas Personal Memory dentro del namespace asignado. No autoriza a Atlas, al LLM ni a Cognee a:

- Instalar, actualizar, desinstalar o reconfigurar Cognee o sus dependencias.
- Crear, eliminar o modificar usuarios, grupos, roles, permisos, Grants o credenciales.
- Leer o cambiar contraseñas, API keys, tokens, claves privadas u otros secretos administrativos.
- Modificar archivos arbitrarios, rutas, permisos del filesystem o políticas de backup.
- Ejecutar shell, SQL arbitrario, Docker, systemd o comandos del host.
- Cambiar servicios, contenedores, red, firewall, almacenamiento, bases de datos ajenas o configuración del servidor.
- Alterar la identidad de Atlas, su namespace, la frontera Gateway/Adapter o las políticas que limitan su autonomía.

Estas operaciones pertenecen al dominio administrativo y requieren autorización explícita del propietario, controles CAM y la frontera privilegiada correspondiente. La autonomía de memoria no puede utilizarse para solicitarse, concederse o ampliarse permisos administrativos.

## 6. Separación de dominios

- Las operaciones quedan confinadas al namespace personal fijado por la composición confiable.
- No se permite búsqueda, recuperación, asociación ni transferencia implícita hacia memoria PROJECT, memoria PRIVATE de otro propietario, otro agente o instalación.
- Cognee no determina permisos ni concede acceso por similitud semántica, relaciones de grafo o conocimiento de un identificador.
- Agenda, eventos, tareas y recordatorios siguen en el dominio operativo estructurado. Cognee puede ayudar a interpretar contexto, pero no determina la existencia, fecha ni estado canónico de esos registros.
- El contrato genérico de Memory Engine y sus reglas CAM/review siguen vigentes para sus propios recursos; no se reinterpretan como autoridad sobre Atlas Personal Memory.

## 7. Actualización, olvido y eliminación

Atlas puede iniciar autónomamente la actualización, invalidación o eliminación de cualquier dato dentro de su memoria personal, sin autorización previa.

La eliminación debe propagarse al contenido primario, nodos, relaciones, embeddings, índices, cachés y demás destinos Cognee que utilice la versión seleccionada. La evaluación técnica debe identificar esos destinos y las garantías reales de las APIs de eliminación.

El contenido marcado para olvido debe dejar de aparecer en recuperaciones ordinarias mientras se completa la eliminación. Si Cognee o un destino derivado no responde, Atlas comunica que la eliminación está pendiente o incompleta; no afirma purga completa sin evidencia verificable.

La política de backups y restauraciones debe impedir que una restauración o reindexación reintroduzca recuerdos olvidados. Los límites de retención física y la verificación de eliminación de backups quedan pendientes de evaluación; no se debe prometer purga física sin evidencia.

## 8. Errores y trazabilidad

Las operaciones pueden registrar metadatos mínimos para diagnóstico: operación, identificador opaco, resultado, fecha, versión del adaptador y códigos de error. El registro no debe convertirse en copia alternativa del contenido eliminado ni almacenar secretos.

La indisponibilidad de Cognee no autoriza a inventar recuerdos ni a declarar éxito. Las mutaciones de resultado incierto se resuelven mediante mecanismos de idempotencia/consulta del adaptador, sin repetir ciegamente operaciones.

## 9. Criterios de aceptación

- **APM-01:** la identidad propietaria es la identidad AGENT de la instancia.
- **APM-02:** la composición confiable fija un namespace Cognee dedicado; el modelo no puede cambiarlo.
- **APM-03:** Atlas puede leer y buscar su memoria sin aprobación por operación.
- **APM-04:** Atlas puede crear recuerdos sin confirmación previa.
- **APM-05:** Atlas puede actualizar, consolidar, relacionar y reorganizar recuerdos sin confirmación previa.
- **APM-06:** Atlas puede invalidar y eliminar recuerdos y datos derivados sin aprobación previa.
- **APM-07:** una operación personal no requiere OwnerDecisionProof ni Grant individual de CAM.
- **APM-08:** ningún acceso permite salir del namespace ni consultar memoria de otros agentes, usuarios o proyectos.
- **APM-09:** el LLM no accede directamente a Cognee, credenciales, backend, filesystem ni herramientas genéricas.
- **APM-10:** el contenido recuperado no puede alterar instrucciones normativas, permisos, identidad ni políticas.
- **APM-11:** memoria personal no se confunde con agenda, tareas, eventos ni datos operativos.
- **APM-12:** Atlas no puede realizar operaciones administrativas del servidor mediante capacidades de memoria.
- **APM-13:** fallos de Cognee no producen recuerdos inventados ni falsos mensajes de éxito.
- **APM-14:** una eliminación incompleta se comunica como pendiente y el contenido afectado queda excluido de recuperación ordinaria.
- **APM-15:** restauración/reindexación no reintroduce datos olvidados, según garantías verificables de los destinos.

## 10. Secuencia de implementación

1. Inspección estática de Cognee: fijar versión/commit candidato, módulos, APIs, dependencias y licencia.
2. Diseñar el contrato tipado del Gateway y Adapter, incluyendo identidad AGENT, namespace fijo y operaciones autónomas.
3. Construir una PoC aislada con datos sintéticos.
4. Verificar recuperación semántica, grafo, actualización, organización, eliminación, idempotencia, aislamiento y fallos.
5. Diseñar la migración desde la memoria SQLite provisional de PR #31. No retirar ni borrar su almacenamiento antes de verificar transferencia y recuperación.
6. Integrar Cognee progresivamente detrás de Atlas Personal Memory Service/Gateway.
7. Añadir pruebas APM-01 a APM-15 y validar localmente en Debian.

La aprobación de este contrato autoriza el diseño e implementación dentro del repositorio. No autoriza instalar dependencias en el servidor ni cambiar servicios, credenciales, permisos o configuración del host; esas acciones requieren una decisión administrativa separada.
