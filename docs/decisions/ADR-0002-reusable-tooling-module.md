# ADR-0002: Módulo independiente y reutilizable de herramientas

- Estado: aceptado como dirección arquitectónica
- Fecha: 2026-12-04

## Contexto

Atlas ya cuenta con partes de una infraestructura propia para planificar solicitudes, describir y validar capacidades, aplicar controles y ejecutar determinadas operaciones. Se ha considerado incorporar PydanticAI para gestionar el ciclo de tool calling, pero no se ha establecido que sea necesario para la arquitectura existente.

Alice es un proyecto separado que podría beneficiarse en el futuro de una infraestructura de herramientas reutilizable. Mantener dos implementaciones independientes de las mismas responsabilidades aumentaría la duplicación y el coste de mantenimiento.

Esta decisión establece una dirección arquitectónica. No constituye una auditoría del código actual ni afirma que todos los componentes descritos estén implementados o listos para extraerse.

## Decisión

1. No incorporar PydanticAI en Atlas por el mero hecho de disponer de un motor de tool calling. Atlas continuará evolucionando su propia estructura mientras esta sea suficiente para sus necesidades.
2. Diseñar, en una etapa posterior y después de una auditoría específica, la extracción gradual de las capacidades reutilizables de Atlas en un módulo independiente.
3. El módulo deberá poder ser consumido por Atlas y, potencialmente, por Alice sin depender internamente de ninguno de los dos proyectos.
4. El núcleo podrá encargarse de responsabilidades comunes como:
   - contratos y esquemas de herramientas;
   - registro y descubrimiento de capacidades;
   - planificación o interpretación estructurada de propuestas;
   - validación de argumentos y propuestas;
   - coordinación de ejecución;
   - interfaces para políticas, aprobaciones y auditoría.
5. La identidad, los permisos, las políticas, las aprobaciones y los servicios propios de cada proyecto permanecerán bajo la autoridad del proyecto anfitrión. El módulo ofrecerá interfaces para integrarlos, pero no sustituirá sus mecanismos de seguridad.
6. Atlas utilizará el módulo mediante un adaptador propio. Una futura integración de Alice utilizará otro adaptador, conectado a sus propios servicios y políticas.
7. PydanticAI, MCP u otras tecnologías externas no serán dependencias obligatorias del núcleo. Podrán evaluarse como adaptadores opcionales si existe una necesidad concreta.
8. La extracción no comenzará hasta que se solicite y se realice una auditoría que determine qué piezas existen, cuáles son reutilizables, qué dependencias deben desacoplarse y qué contratos faltan.

## Límites y principios

- No copiar el código de Atlas a una nueva carpeta y considerarlo un módulo independiente.
- No permitir que el módulo se convierta en una autoridad autónoma de permisos.
- No trasladar al núcleo reglas específicas de CAM, workspace, identidad o políticas de Atlas.
- No acoplar el núcleo a la memoria, identidad o arquitectura interna de Alice.
- Mantener la compatibilidad con el enfoque local-first y security-first de ambos proyectos.
- Extraer gradualmente y conservar el comportamiento existente de Atlas durante la transición.

## Consecuencias

- Se evita añadir PydanticAI a Atlas sin una necesidad demostrada.
- Se establece una posible vía para reutilizar infraestructura entre Atlas y Alice y reducir duplicación futura.
- La independencia real del módulo dependerá de contratos claros y de la separación entre mecanismos comunes y políticas del proyecto anfitrión.
- La auditoría, el diseño detallado de interfaces y la extracción quedan como trabajo futuro; esta decisión no autoriza por sí sola cambios de implementación.
- Hasta que exista una extracción validada, Atlas sigue siendo el origen de la implementación y Alice no depende de este módulo.

## Secuencia prevista

1. Auditar la infraestructura existente cuando se autorice.
2. Elaborar el mapa de componentes reutilizables, dependencias y límites.
3. Definir los contratos públicos del módulo y los puertos de integración.
4. Extraer las piezas comunes de forma incremental.
5. Integrar Atlas mediante su adaptador y verificar localmente el comportamiento.
6. Documentar una posible integración futura de Alice, sin introducirla antes de que sea necesaria.
