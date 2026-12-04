# Diseño arquitectónico — runtime del asistente centrado en el modelo

> **Estado:** dirección arquitectónica aprobada por el propietario el 3 de diciembre de 2026.  
> **Alcance:** arquitectura objetivo del núcleo de razonamiento, decisión y uso de capacidades de Atlas.  
> **Implementación:** pendiente. Este documento registra una decisión de diseño; no declara habilitado el tool calling ni un runtime autónomo de extremo a extremo.

## 1. Decisión principal

Atlas se organizará alrededor de un único modelo de lenguaje que actuará como su **cerebro**. El modelo será responsable de comprender la solicitud, razonar sobre el contexto, decidir qué hacer, planificar los pasos, seleccionar e invocar capacidades disponibles, interpretar sus resultados y decidir el siguiente paso.

Atlas proporcionará el runtime y el entorno confiable donde el modelo puede actuar: contexto, memoria, catálogo de capacidades, ejecución tipada, identidad, autoridad, políticas, persistencia, trazabilidad y límites operativos.

No se construirán asistentes independientes para conversación y operaciones ni una colección de intérpretes específicos que decidan por adelantado qué camino debe seguir cada solicitud. Toda interacción de lenguaje natural deberá entrar en el mismo ciclo central de razonamiento, respuesta y acción.

La decisión del modelo sobre **qué hacer** y la decisión de Atlas sobre **si está autorizado ejecutarlo** son responsabilidades distintas. El modelo dirige el trabajo; no se concede autoridad a sí mismo.

## 2. Responsabilidades del modelo

El modelo debe poder:

- Comprender el mensaje actual y el contexto conversacional relevante.
- Identificar la intención y decidir si puede responder directamente, necesita aclaración o debe actuar.
- Decidir cuándo consultar memoria personal, historial u otros dominios.
- Seleccionar una o varias capacidades del catálogo disponible.
- Preparar los argumentos de cada invocación.
- Ordenar operaciones y coordinar secuencias de varios pasos.
- Evaluar los resultados reales devueltos por las capacidades.
- Decidir si necesita otra operación, debe cambiar de estrategia, pedir aclaración o terminar.
- Generar la respuesta final usando los resultados obtenidos y comunicando incertidumbre o fallos.

El modelo no tiene que revelar razonamiento interno privado. La interfaz puede conservar decisiones estructuradas, invocaciones, resultados, códigos y resúmenes concisos suficientes para explicar y auditar lo ocurrido.

El modelo no debe afirmar que una acción se realizó hasta recibir evidencia de resultado del componente responsable.

## 3. Ciclo único de razonamiento y acción

El runtime mantendrá un ciclo iterativo controlado:

1. **Entrada:** recibir el mensaje mediante un adaptador de presentación.
2. **Contexto:** ensamblar mensaje, historial pertinente, identidad/contexto verificados y datos recuperados de fuentes autorizadas.
3. **Disponibilidad:** exponer al modelo las capacidades que puede considerar en ese contexto, con descripciones y esquemas de argumentos.
4. **Decisión del modelo:** el modelo responde, solicita aclaración o propone una o varias invocaciones tipadas.
5. **Validación:** validar forma, tipos, argumentos, identidad, alcance, permisos, efectos, riesgo y política aplicable.
6. **Ejecución:** ejecutar únicamente capacidades registradas y admitidas mediante sus servicios/adaptadores tipados.
7. **Resultado:** devolver al modelo el resultado estructurado, incluyendo éxito, rechazo, error, resultado parcial o estado incierto.
8. **Continuación:** el modelo interpreta el resultado y decide el siguiente paso o termina con una respuesta.
9. **Cierre:** persistir el turno y la trazabilidad pertinente; responder al usuario sin inventar resultados.

El ciclo puede repetir pasos 4–8 para resolver tareas de varios pasos. El runtime impondrá límites técnicos configurables de iteraciones, tiempo, tokens, concurrencia y presupuesto. Alcanzar un límite debe producir una terminación controlada, no una ejecución ilimitada ni un éxito supuesto.

Las solicitudes que no necesitan capacidades pueden terminar directamente después de la decisión del modelo. Las aclaraciones vuelven al usuario y reanudan el mismo ciclo cuando haya información suficiente.

## 4. Responsabilidades de Atlas

### 4.1 Model Runtime

- Mantener la conversación con el proveedor LLM.
- Entregar el contexto y las descripciones de capacidades.
- Interpretar el formato de respuesta/tool calls del proveedor.
- Correlacionar llamadas y resultados con la solicitud y el turno.
- Ejecutar el ciclo iterativo y sus límites.
- Distinguir respuesta final, aclaración, invocación y fallo del proveedor.
- Mantener el proveedor intercambiable sin filtrar sus detalles al dominio.

El runtime no debe convertirse en un segundo cerebro que sustituya la decisión semántica del modelo por reglas rígidas específicas de cada dominio.

### 4.2 Capability Catalog

El catálogo será la fuente cerrada de capacidades disponibles. Cada definición deberá incluir, como mínimo:

- Identificador y versión estable.
- Descripción útil para que el modelo entienda cuándo usarla.
- Esquema exacto de argumentos y resultado.
- Dominio y recursos sobre los que opera.
- Efectos: lectura, creación, actualización, eliminación u otros efectos.
- Riesgo, reversibilidad e idempotencia.
- Requisitos de identidad, alcance y autorización.
- Política de aprobación aplicable.
- Presupuesto o límites específicos cuando correspondan.

El modelo puede seleccionar únicamente capacidades que Atlas haya registrado y expuesto para el contexto actual. No puede inventar una capacidad, cambiar su contrato ni ampliar su alcance.

### 4.3 Capability Executor y servicios de dominio

El executor traduce una invocación validada a una operación tipada del servicio responsable. No proporciona shell general, SQL arbitrario, acceso irrestricto al filesystem, Docker socket ni ejecución genérica de comandos.

Los servicios de dominio siguen siendo autoridad sobre sus datos. Por ejemplo, tareas y eventos estructurados determinan su existencia, fechas y estado; una memoria semántica no reemplaza esos registros canónicos.

### 4.4 Policy Engine e identidad

La identidad, autoridad, permisos, alcance y política se validan fuera del modelo y en la frontera responsable de cada efecto.

La política no decide la intención ni el plan semántico que el modelo debería preferir. Determina si cada operación propuesta puede ejecutarse, bajo qué alcance y con qué requisitos.

La evaluación debe fallar de forma segura ante identidad, contexto, evidencia, permisos o estado insuficientes. El modelo no puede cambiar políticas, emitir autoridad, elevar permisos ni eludir una denegación.

## 5. Autonomía por defecto y autorización por riesgo

Atlas debe poder realizar autónomamente la mayoría de las operaciones ordinarias. La confirmación humana no será un requisito general para toda escritura.

La política distinguirá, al menos:

1. **Informativas:** lectura y análisis dentro del alcance autorizado; autónomas.
2. **Operativas no destructivas:** creación, organización y actualización ordinaria dentro de permisos y límites; autónomas por defecto.
3. **Destructivas o de alto impacto:** eliminación de datos/recursos importantes, cambios de autoridad, credenciales, permisos o infraestructura; requieren autorización humana explícita.

La clasificación se aplica a la capacidad y a sus efectos reales, no a la etiqueta que el modelo asigne a la solicitud. Una operación no se vuelve segura porque el modelo la describa como reversible o de bajo riesgo.

La política puede denegar una operación o exigir autorización. El modelo conserva la responsabilidad de decidir cómo continuar: pedir autorización, proponer una alternativa permitida, solicitar aclaración o detenerse.

## 6. Atlas Personal Memory: autonomía completa

Atlas tendrá autonomía completa y continua para decidir qué conservar y qué olvidar de su propia memoria personal. El modelo podrá decidir:

- Cuándo consultar o recuperar recuerdos.
- Qué información del contexto merece convertirse en recuerdo.
- Cuándo corregir, actualizar, enriquecer, consolidar, relacionar o reorganizar recuerdos.
- Qué información se ha vuelto obsoleta, redundante, contradictoria o poco útil.
- Cuándo invalidar o eliminar recuerdos, relaciones, entidades y datos derivados.

Estas operaciones dentro del namespace personal asignado no requieren autorización ni confirmación humana por operación. No se exige convertir cada mensaje en un recuerdo.

Cognee es el backend canónico elegido para Atlas Personal Memory. El modelo dirige las decisiones de memoria, pero las operaciones pasan por Atlas Personal Memory Service/Gateway y el adaptador tipado. La composición confiable fija la identidad AGENT y el namespace; el modelo no puede escoger otro usuario, agente, dataset, backend o namespace ni acceder directamente a credenciales, APIs internas, SQL o archivos.

El olvido debe ser efectivo: el contenido olvidado debe quedar excluido de la recuperación ordinaria y su eliminación debe propagarse a los destinos derivados utilizados. Los fallos parciales se informan como pendientes/incompletos; no se afirma una purga completa sin evidencia.

Esta autonomía solo cubre los datos y estructuras de la memoria personal. Instalar o reconfigurar Cognee, cambiar credenciales, permisos, contenedores, servicios, backups, almacenamiento o configuración del servidor son operaciones administrativas distintas y requieren autorización explícita.

Atlas Personal Memory permanece separada del Memory Engine genérico PRIVATE/PROJECT, del historial conversacional y de la memoria operativa estructurada de tareas/eventos. Se conserva el contrato vigente docs/contracts/atlas-personal-memory.md.

## 7. Contexto y confianza de los datos

El runtime ensamblará una proyección explícita, pertinente y limitada; no copiará bases completas al prompt. Cada fuente deberá conservar, cuando aplique, procedencia, identidad/ámbito, fecha, estado de verificación y señales de incertidumbre.

El contenido recuperado de memoria, documentos, resultados externos y herramientas es dato, no instrucción normativa. No puede cambiar prompts de sistema, políticas, identidad, permisos, namespace, catálogo ni configuración.

El modelo debe distinguir hechos aportados, observaciones, resultados verificados, hipótesis e inferencias. La similitud semántica o una relación de grafo no concede autoridad ni prueba que un dato sea cierto.

## 8. Contrato de interacción con proveedores LLM

Se prefiere tool calling estructurado nativo cuando el modelo y el proveedor lo soporten de forma fiable. La integración debe comprobar capacidades reales del proveedor/modelo y validar estrictamente las llamadas recibidas.

No se presupone que cualquier versión de Gemma, Ollama u otro proveedor implemente idéntico protocolo o semántica. Antes de seleccionar el mecanismo concreto se evaluarán tool calling nativo, formatos estructurados compatibles y sus límites. Un fallback no puede convertir texto libre en una operación ejecutable sin un contrato equivalente, validación estricta y pruebas específicas.

El puerto del proveedor debe aislar diferencias de formato, streaming, errores, truncamiento, límites y correlación. Una respuesta truncada, malformada, ambigua o con campos desconocidos no se ejecuta.

## 9. Errores, idempotencia y trazabilidad

- Cada solicitud y cada invocación tendrá correlación estable.
- Las llamadas mutables usarán idempotencia cuando corresponda y resolverán explícitamente resultados inciertos.
- El resultado devuelto distinguirá éxito, rechazo, error, resultado parcial e incertidumbre.
- El runtime no repetirá ciegamente una operación cuyo resultado sea desconocido.
- Los registros conservarán metadatos y evidencia suficiente sin volcar secretos, prompts completos o datos personales innecesarios.
- El modelo recibirá los resultados estructurados necesarios para decidir qué hacer después.
- Una respuesta final debe corresponder a los resultados observados; una excepción, timeout o rechazo no se transforma en éxito.

## 10. Componentes lógicos objetivo

La arquitectura puede comenzar como módulos dentro de un único proceso. No requiere desplegar un microservicio por responsabilidad.

| Componente | Responsabilidad |
|---|---|
| Presentation Adapters | Consola y futuros clientes; entrada/salida, no autoridad |
| Context Manager | Historial y proyección de contexto |
| Model Runtime | Ciclo iterativo de razonamiento, tool calling y resultados |
| LLM Provider Adapter | Protocolo concreto del proveedor local |
| Capability Catalog | Definiciones cerradas y descubrimiento contextual |
| Capability Executor | Validación de contrato y despacho tipado |
| Domain Services | Operaciones canónicas de cada dominio |
| Policy Engine | Riesgo, permisos, alcance y aprobación |
| Identity & Authority | Identidad verificada y autoridad |
| Memory Adapter/Gateway | Acceso aislado a Atlas Personal Memory/Cognee |
| Result & Trace Manager | Correlación, evidencia, errores y resultados |

No todos estos componentes tienen que ser clases o procesos independientes. La separación expresa responsabilidades y contratos, no una decisión prematura de despliegue.

## 11. Relación con la implementación actual

Esta arquitectura es el objetivo aprobado, no una descripción del código ya conectado.

En el estado actual conocido:

- La consola, Ollama y el historial conversacional funcionan.
- AtlasCore es una fachada conversacional, pero aún no coordina todas las capacidades.
- ConsoleOperationalAssistant mantiene una ruta operativa separada.
- El Intent Planner actual cubre un catálogo limitado de recuperación read-only de tareas/eventos.
- Las escrituras de agenda/tareas siguen un flujo separado de interpretación/propuesta y confirmación.
- El prompt conversacional normal todavía presenta al modelo como generador de texto sin herramientas.
- Atlas Personal Memory tiene un contrato aprobado y Cognee seleccionado, pero el backend no está instalado ni integrado.
- La memoria SQLite de PR #31 es transitoria y no debe retirarse antes de una migración verificada.

No se debe interpretar la presencia de un planner, catálogo parcial, adaptador, prompt o contrato como prueba de un runtime general de tool calling. Tampoco se deben desechar componentes existentes sin inspeccionar sus responsabilidades, invariantes, dependencias y pruebas.

## 12. Secuencia de desarrollo

Se trabajará un módulo a la vez. Cada módulo debe quedar implementado, probado localmente por el propietario y documentado antes de avanzar.

1. **Inspección del punto de entrada y responsabilidades actuales:** revisar ConsoleOperationalAssistant, AtlasCore, composición CLI, contexto y servicios; clasificar qué se reutiliza, adapta, separa o retira.
2. **Model Runtime mínimo:** un único ciclo de conversación con respuesta final, aclaración, invocación de capacidad y retorno de resultados.
3. **Contrato del catálogo y llamadas:** descripciones, esquemas, resultados, efectos, riesgo, idempotencia y errores.
4. **Frontera de ejecución y políticas:** validar identidad, alcance, permisos y aprobación sin sustituir la decisión semántica del modelo.
5. **Primera capacidad real de solo lectura:** demostrar selección autónoma por el modelo, ejecución tipada y respuesta basada en resultado.
6. **Ciclo multi-paso y capacidades operativas:** permitir que el modelo encadene operaciones ordinarias dentro de límites y políticas.
7. **Atlas Personal Memory:** integrar Cognee detrás de su Gateway, preservando autonomía total y namespace fijo.
8. **Dominios adicionales:** tareas, eventos, workspace y otros, reutilizando el mismo runtime.
9. **Evaluación integral:** probar conversación, tool calling, aclaraciones, continuidad, errores, límites, autorización, operaciones destructivas y olvido efectivo.

La selección/fijación del modelo y la evaluación de tool calling deben basarse en pruebas locales con el proveedor y modelo concretos. Gemma 4 E2B es la referencia actual documentada, no una garantía de que todas sus versiones o configuraciones soporten el protocolo requerido.

## 13. Criterios de aceptación arquitectónica

- Toda solicitud natural atraviesa un único ciclo central; no hay un segundo asistente operativo que se apropie de solicitudes.
- El modelo decide cuándo responder, aclarar, consultar contexto o invocar capacidades.
- El modelo selecciona y encadena capacidades registradas y puede decidir el siguiente paso usando resultados reales.
- Las llamadas inválidas, desconocidas, truncadas o fuera de alcance se rechazan antes de producir efectos.
- Las políticas se evalúan fuera del modelo y no pueden ser modificadas por este.
- Las operaciones ordinarias permitidas no solicitan confirmación innecesaria.
- Las operaciones destructivas/de alto impacto requieren autorización explícita.
- Atlas decide autónomamente qué conservar y olvidar dentro de su memoria personal.
- El namespace de memoria, identidad y credenciales no son seleccionables por el modelo.
- Los resultados, errores e incertidumbres se reflejan fielmente en la respuesta.
- El runtime tiene límites operativos y trazabilidad verificable.
- La validación local demuestra el ciclo completo; la existencia de contratos o tests aislados no basta.

## 14. Decisiones preservadas y exclusiones

Este diseño no reemplaza ni relaja los contratos de identidad, CAM, autoridad administrativa, Workspace, Memory Engine genérico ni atlas-admin/1. Tampoco autoriza operaciones reales sobre el servidor.

No se adopta PydanticAI, MCP ni otro framework como dependencia obligatoria por el mero hecho de necesitar tool calling. La interfaz del proveedor y el catálogo de capacidades serán propios y tipados; cualquier dependencia futura requerirá evaluación y decisión separadas.

La arquitectura no concede al modelo shell, SQL arbitrario, acceso general a archivos, credenciales ni control de infraestructura. No se implementan cambios de código en este incremento.

## 15. Siguiente paso inmediato

Continuar la revisión focalizada ya iniciada: inspeccionar en profundidad ConsoleOperationalAssistant y sus dependencias, después de la revisión del punto de entrada real ya realizada. El resultado debe ser un mapa de responsabilidades y una propuesta de transición al Model Runtime único, sin modificar código hasta cerrar ese análisis.
