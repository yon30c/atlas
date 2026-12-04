# Evaluación y adaptación de Cognee para Atlas Personal Memory

> Estado: **seleccionado para Atlas Personal Memory**. El contrato de autonomía está aprobado; la inspección estática, fijación de versión, diseño del adaptador y PoC aislada siguen pendientes. Cognee no está instalado ni integrado en el runtime.
> Rama documental actualizada: `work/personal-assistant-memory-foundation`.
> Repositorio de Atlas: `yon30c/atlas`.
> Fecha de registro: 17 de noviembre de 2026.

## 1. Objetivo

Este documento evalúa la integración técnica de Cognee como backend canónico de Atlas Personal Memory. La decisión de producto ya está aprobada: Atlas gestionará autónomamente su memoria personal mediante Cognee. La evaluación debe fijar una versión concreta, revisar módulos/dependencias y demostrar el adaptador y sus límites antes de integrar el runtime.

## 2. Decisión de trabajo

La evaluación técnica queda priorizada como siguiente trabajo de la línea de memoria personal. Cognee será el almacenamiento canónico y motor cognitivo de Atlas Personal Memory, detrás de un adaptador. No será autoridad de identidad, permisos, configuración ni administración del sistema. El Memory Engine genérico y la memoria operativa estructurada permanecen como dominios separados.

## 3. Capacidades de Cognee que interesa evaluar

Cognee se presenta como un motor de memoria/conocimiento para aplicaciones de IA. Las capacidades que justifican su evaluación incluyen:

- Ingesta y procesamiento de contenido.
- Extracción de entidades y relaciones.
- Construcción y consulta de grafos de conocimiento.
- Embeddings y recuperación semántica.
- Recuperación contextual y enfoques GraphRAG.
- Enriquecimiento y transformación de conocimiento mediante modelos.
- Abstracciones para proveedores de modelos, almacenamiento y bases de datos.

Estas capacidades son el conjunto inicial que se evaluará para su integración. La selección final de módulos y APIs depende de verificar la versión concreta, madurez, límites, configuración y dependencias transitivas.

## 4. Límites de autoridad: responsabilidades de Atlas

Cognee será la autoridad de almacenamiento y estructura cognitiva del contenido de Atlas Personal Memory, pero no será la autoridad de identidad, permisos ni administración del sistema. Sus mecanismos propios de usuarios, espacios o permisos no sustituyen la frontera confiable de Atlas.

Atlas conservará el control de:

- Identidad AGENT de la instancia y binding confiable con un único namespace Cognee.
- Decisión autónoma sobre qué recuerdos personales crear, consultar, actualizar, organizar, relacionar e invalidar/eliminar.
- Frontera de acceso mediante Atlas Personal Memory Service/Gateway y Cognee Adapter.
- Separación entre memoria personal, Memory Engine genérico PRIVATE/PROJECT y memoria operativa estructurada.
- Procedencia, distinción entre hechos e inferencias y comunicación de incertidumbre.
- Límites de datos, egress y tratamiento de errores.
- Administración del servidor, permisos, credenciales, configuración y servicios, que permanecen fuera de la autonomía de memoria y requieren autorización administrativa.

Cognee es el backend canónico de contenido y estructuras semánticas de la memoria personal. Una coincidencia semántica o arista del grafo no concede acceso a otro namespace ni amplía la autoridad del agente.

## 5. Modelo conceptual de memoria para Atlas

La dirección aprobada separa Atlas Personal Memory (Cognee), memoria operativa estructurada y memoria genérica de proyecto (Memory Engine/CAM). La memoria de proyecto permanece fuera de esta integración.

### 5.1 Memoria personal

Conocimiento persistente propio de la instancia Atlas: continuidad del agente, contexto útil, preferencias conocidas del propietario, decisiones, hechos y relaciones. Pertenece a la identidad AGENT de Atlas y se gestiona autónomamente dentro de su namespace Cognee dedicado, conservando procedencia e incertidumbre.

### 5.2 Memoria operativa (dominio separado)

Agenda, eventos, citas, tareas, pendientes y recordatorios se almacenarán en un dominio estructurado propio, con servicios y estados canónicos. Este dominio no se implementa como memoria semántica de Cognee ni depende de similitud vectorial para determinar fechas, estados o existencia de registros. Cognee no será fuente de verdad operativa.

### 5.3 Memoria de proyecto (fuera de prioridad inmediata)

Conocimiento asociado a un proyecto: objetivos, requisitos, decisiones, documentación, arquitectura, restricciones, estado y contexto operativo. Debe permanecer aislado de otros proyectos salvo autorización explícita.

### 5.4 Memoria relacional o Graph Memory

Capa que conecta recuerdos, entidades y conceptos para descubrir relaciones y mejorar la recuperación contextual. Atlas debería poder detectar relaciones candidatas aunque el usuario no haya declarado explícitamente que dos recuerdos están relacionados.

Se deben distinguir al menos:

- Relaciones explícitas: declaradas directamente o respaldadas por una fuente explícita.
- Relaciones inferidas: propuestas por procesamiento o análisis automático.
- Relaciones aceptadas/confirmadas: Atlas puede aceptarlas autónomamente cuando la evidencia y la confianza satisfagan sus reglas internas; no requieren aprobación humana. La procedencia y el carácter inferido deben permanecer identificables.

Las relaciones inferidas deben conservar evidencia, procedencia, método y grado de confianza; no se convertirán automáticamente en hechos confirmados. Una correlación o proximidad semántica no demuestra causalidad.

El grafo debería poder referenciar recuerdos y entidades canónicas mediante identificadores, en vez de duplicar indiscriminadamente el contenido. El diseño final debe definir cómo se manejan versiones, borrado, invalidación y referencias rotas.

La relación entre memoria personal y memoria de proyecto no se habilitará por defecto. Toda consulta o conexión entre ámbitos debe pasar por la autorización de Atlas.

## 6. Arquitectura candidata

La arquitectura de referencia es:

```
                 Atlas Assistant / Agent
                       |
          Context Assembly / LLM Router
             /                    \\
 Atlas Personal Memory       Operational Services
 Service / Gateway                  |
         |                   Structured Operational Store
   Cognee Adapter                    |
         |                   Events / Tasks / Reminders
 Cognee — canonical
 personal memory store
 (graph / vector / selected stores)

 Memory Engine + Memory Gateway/CAM remain a separate domain for generic PRIVATE/PROJECT memory.
```

El modelo LLM recibe una proyección contextual autorizada y genera la respuesta natural. No se comunica directamente con los almacenes.

Responsabilidades:

- **Atlas Personal Memory Service:** decide y coordina autónomamente las operaciones sobre la memoria propia de Atlas.
- **Atlas Personal Memory Gateway:** valida identidad AGENT y namespace fijo; es la única frontera de acceso al backend.
- **Cognee Adapter:** traduce el contrato de Atlas a las APIs seleccionadas de Cognee y normaliza resultados/errores.
- **Cognee Core y backends:** almacenamiento canónico del contenido personal y capacidades de grafo, entidades, relaciones, embeddings e indexación semántica.
- **Memory Engine + Gateway/CAM:** dominio separado para memoria genérica PRIVATE/PROJECT; sus aprobaciones no se trasladan a Atlas Personal Memory.
- **Operational Store:** almacenamiento estructurado independiente para agenda, citas, tareas y recordatorios; fuente de verdad del estado operativo.
- **Proveedor de modelos:** inicialmente se evaluará compatibilidad con modelos locales/Ollama, sin asumir que todos los flujos funcionarán igual con cada modelo.

Los nombres y límites de los componentes son una arquitectura candidata. Se deberán contrastar con los módulos existentes de Memory Engine y evitar duplicar infraestructura ya implementada.

## 7. Opciones de reutilización para una evaluación futura

### A. Dependencia externa + adaptador Atlas (seleccionada)

Consumir Cognee sin modificarlo y encapsularlo detrás del Cognee Adapter de Atlas.

- Mantiene Cognee sustituible sin cambiar el contrato de Atlas Personal Memory.
- Evita acoplar los contratos de Atlas a tipos internos del proveedor.
- Permite limitar las capacidades y dependencias incorporadas.
- Es la estrategia aprobada; la evaluación técnica debe verificar que la versión elegida cumple el contrato y detectar cualquier limitación antes de integrarla.

### B. Fork personalizado

Mantener una bifurcación de Cognee cuando se demuestre que son necesarios cambios profundos que no pueden resolverse limpiamente desde el adaptador.

- Mayor control sobre el comportamiento interno.
- Añade responsabilidad de sincronizar cambios upstream, revisar seguridad y mantener dependencias.
- No se hará un fork preventivo.

### C. Extracción selectiva de módulos

Tomar solo los módulos necesarios y mantenerlos dentro de una implementación propia de Atlas.

- Mayor control y menor superficie funcional innecesaria.
- Puede reducir dependencias y facilitar adaptar contratos.
- Requiere mapear dependencias internas, licencias y obligaciones de atribución.
- Solo se elegirá después de comprender la cohesión y el acoplamiento del código.

No se copiarán módulos por nombre o conveniencia sin analizar sus dependencias internas, contratos y licencias.

## 8. Licencia y procedencia

La revisión realizada identificó el repositorio público de Cognee bajo **Apache License 2.0**. En los archivos revisados, `pyproject.toml` declaraba `Apache-2.0`; la versión observada en ese archivo era v1.6.6, mientras que la página de releases mostraba v1.6.7. Estos datos son una referencia de la revisión del 17 de noviembre de 2026 y deben verificarse de nuevo al seleccionar el commit/tag concreto.

La licencia Apache 2.0 permite uso, modificación y distribución, sujeto a sus condiciones. Antes de incorporar código se debe:

- Conservar copias de la licencia y los avisos de copyright aplicables.
- Indicar de forma clara los archivos que hayan sido modificados.
- Incluir el archivo NOTICE cuando corresponda y conservar sus avisos pertinentes.
- Revisar las licencias de dependencias directas y transitivas.
- Registrar origen, versión, commit, cambios locales y componentes reutilizados.
- No asumir que el nombre o las marcas Cognee quedan licenciados por la licencia de código.

La revisión de este documento no constituye una auditoría legal completa ni una aprobación de redistribución.

Repositorio de referencia: https://github.com/topoteretes/cognee

## 9. Plan de evaluación

### Etapa 1 — Inspección estática (siguiente paso)

Sin instalar ni ejecutar Cognee:

1. Fijar el tag/commit que se evaluará.
2. Revisar estructura de carpetas y responsabilidades de cada módulo.
3. Leer documentación de arquitectura, configuración y extensibilidad.
4. Inspeccionar `pyproject.toml`, dependencias y extras opcionales.
5. Trazar los flujos principales de ingesta, extracción, persistencia y búsqueda.
6. Identificar interfaces públicas frente a módulos internos.
7. Localizar integraciones con proveedores LLM, embeddings, bases de datos y grafos.
8. Revisar autenticación, aislamiento multiusuario, borrado, actualización y observabilidad.
9. Identificar dependencias pesadas, código acoplado y puntos de extensión.
10. Producir una matriz de componentes: reutilizar, adaptar, reemplazar o descartar.

**Resultado esperado:** informe de arquitectura y dependencias, con rutas concretas del código y riesgos; todavía sin cambios en Atlas ni instalación de Cognee.

### Etapa 2 — Diseño del adaptador

- Comparar las APIs de Cognee con el contrato APM de Atlas Personal Memory, no con el ciclo de review del Memory Engine genérico.
- Definir el binding de identidad AGENT, namespace/dataset fijo, IDs opacos, procedencia y formato de resultados.
- Definir operaciones tipadas de búsqueda/lectura, creación, actualización, consolidación, organización, relaciones e invalidación/eliminación.
- Establecer cómo se impide que el modelo elija el namespace, acceda directamente a Cognee o amplíe su autoridad.
- Definir propagación y verificación de eliminación sobre contenido, grafo, embeddings, índices y cachés.
- Definir idempotencia, resolución de resultados inciertos, límites de datos y tratamiento de errores.

**Resultado esperado:** contrato del Gateway/Adapter revisable, matriz APM de conformidad y lista de incompatibilidades.

### Etapa 3 — Prueba de concepto aislada

Solo después de aprobar el diseño:

- Crear un entorno descartable y aislado.
- Usar datos sintéticos, no recuerdos personales ni datos reales de proyectos.
- Medir calidad de extracción, relaciones, recuperación y precisión.
- Probar aislamiento del namespace, autonomía CRUD, actualización, organización y eliminación.
- Verificar que los recuerdos recuperados no actúan como instrucciones ni modifican políticas.
- Evaluar latencia, uso de recursos, fallos, idempotencia y recuperación.
- Registrar resultados reproducibles y dependencias exactas.

La PoC no se conectará al Assistant habitual ni al servidor de uso diario y no se considerará por sí misma una integración operativa de Atlas.

### Etapa 4 — Selección del conjunto integrado

Con evidencia de las etapas anteriores:

- Confirmar la versión/tag/commit fijado.
- Seleccionar los módulos y APIs necesarios para ingesta, extracción de relaciones y recuperación semántica de memoria personal.
- Registrar dependencias directas/transitivas, configuración local, licencias y obligaciones de atribución.
- Documentar incompatibilidades y límites del adaptador.
- Mantener la estrategia externa + adaptador; no crear un fork ni extraer módulos sin una necesidad demostrada.

La evaluación puede bloquear una capacidad concreta si la versión elegida presenta un riesgo no mitigable, pero no reabre por defecto la decisión de usar Cognee.

### Etapa 5 — Integración progresiva con Atlas

La integración comenzará por Atlas Personal Memory mediante un namespace Cognee dedicado y el adaptador tipado. Atlas tendrá autonomía completa de gestión dentro de ese namespace, sin aprobación por operación; la frontera confiable impide acceso a otros espacios y dominios.

La memoria operativa seguirá en su dominio estructurado independiente. Assistant consultará ambos dominios mediante sus servicios y ensamblará el contexto que recibe el LLM. El resultado verificado vuelve al modelo para redactar la respuesta, sin darle acceso directo a los almacenes.

Se respetará el orden general de integración de Atlas y el Recovery Gate seguirá cerrado hasta satisfacer sus propios criterios.

## 10. Criterios de aceptación de la evaluación

La evaluación no se considerará terminada hasta poder responder con evidencia:

- ¿Qué módulos concretos de Cognee necesitamos y cuáles no?
- ¿Qué dependencias arrastra cada módulo elegido?
- ¿Podemos usarlo sin fork?
- ¿Qué parte del modelo de memoria de Atlas no encaja con Cognee?
- ¿Cómo se verifica la identidad AGENT y el binding del namespace antes de recuperar contenido?
- ¿Cómo se propagan actualización, invalidación y olvido?
- ¿Cómo se distinguen relaciones inferidas de hechos confirmados?
- ¿Podemos sustituir Cognee sin rediseñar el contrato de Atlas Personal Memory?
- ¿Qué coste operativo y de mantenimiento introduce?
- ¿Qué obligaciones de licencia y atribución aplican a los componentes seleccionados?

## 11. Riesgos y restricciones

- No confundir extracción automática con verdad: las relaciones inferidas pueden ser erróneas.
- No permitir que la recuperación semántica atraviese scopes sin autorización.
- No delegar CAM, identidad ni propiedad de datos en Cognee.
- No duplicar el historial conversacional dentro de la memoria de producto automáticamente.
- No acoplar los contratos de Atlas a tipos internos de Cognee.
- No asumir que una función presente en Cognee es necesaria para Atlas.
- No instalar dependencias externas ni ejecutar código de Cognee en el host o servidor durante la etapa estática.
- No modificar el servidor Debian, servicios, usuarios, permisos ni configuración protegida como parte de esta evaluación.
- Registrar versión y commit exactos para que los resultados sean reproducibles.

## 12. Relación con el roadmap de Atlas

Esta evaluación es la línea técnica prioritaria para materializar Atlas Personal Memory sobre Cognee, separada del Memory Engine genérico y de la memoria operativa. El análisis estático y la PoC aislada son los siguientes pasos; la integración con Assistant comenzará después de verificar namespace, aislamiento, CRUD autónomo, eliminación y fallos del backend.

---

## Referencias revisadas

- Cognee — repositorio: https://github.com/topoteretes/cognee
- Licencia Apache 2.0 del repositorio: `LICENSE`
- Metadatos de paquete y dependencias: `pyproject.toml`
- Guía de estructura y contribución: `AGENTS.md`
- Releases del proyecto: https://github.com/topoteretes/cognee/releases

**Estado actual:** Cognee está seleccionado como backend canónico de Atlas Personal Memory y el adaptador es la estrategia aprobada. La inspección estática, fijación de versión y PoC aislada siguen pendientes. No hay instalación ni integración de Cognee en Atlas.
