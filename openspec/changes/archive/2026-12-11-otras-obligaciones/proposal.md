## Why

Las normas fijan plazos de cumplimiento que no son su vigencia: «deberán
presentar, a más tardar el 31 de enero de 2027, …» (NCG 579/2026). El parser
los excluye a propósito de `vigencia` —si no, se harían pasar por fechas de
entrada en vigor—, así que hoy no aparecen en ninguna vista. Son, sin embargo,
tareas concretas con fecha que la DGTI tiene que implementar. Un relevamiento
de los 102 PDF de 2024 en adelante encontró hitos de este tipo en 10 normas
(5 por venir: NCG 563/564, 565, 573 y 579), así que no es un caso aislado.

## What Changes

- El parser extrae un campo nuevo, `obligaciones`, con los hitos de
  cumplimiento que el documento fecha **explícitamente** («a más tardar el
  <fecha>», «tendrán plazo hasta el <fecha>», «antes del <fecha>»). Separado de
  `vigencia`: no la toca ni la alimenta.
- El Calendario de la Agenda muestra esos hitos como tarjetas con rótulo y
  color propios («Obligación»), distinguibles de las vigencias, con un enlace a
  la pestaña nueva.
- Pestaña nueva **«Otras obligaciones»**: agenda de tareas que emanan de las
  normas, ordenada por fecha, con las por venir arriba y las vencidas abajo
  (plegadas), cada una con su norma, el texto del plazo y el sujeto obligado.
- Cuando una norma posterior **modifica el plazo** de otra (NCG 563 sobre la
  549: 01-02-2027 → 01-04-2027), se muestra sólo el vigente y el reemplazado
  queda como antecedente en el detalle.
- Fase 1 deja fuera las obligaciones **recurrentes** (NCG 539: 30-01 y 31-07
  de cada año) y las **relativas a un hecho** («10 días desde la constitución
  de la garantía»): no tienen una fecha que poner en el calendario.
- Campo nuevo en `data/daily/`: se avisa a la Malla CMF por `recados/`. No se
  cambia ningún campo existente.

## Capabilities

### New Capabilities
- `otras-obligaciones`: extracción de hitos de cumplimiento con fecha
  explícita, su presentación en el Calendario y en una pestaña propia, y la
  regla de reemplazo cuando una norma posterior cambia el plazo.

### Modified Capabilities
<!-- Ninguna: relaciones-listado no cambia. -->

## Impact

- `scraper/parser.py`: `_parse_obligaciones` y su salida en `parse_pdf`.
- `scraper/store.py`: `ensamblar_entrada` guarda `obligaciones`.
- `scraper/dashboard.py`: hitos de obligación en `_hitos_agenda` /
  `_render_ag_tarjeta`, pestaña nueva, CSS móvil (tarjetas bajo 640px).
- `scraper/revisiones.py` / `data/revisiones.csv`: columna para corregir o
  descartar una obligación a mano (ver design).
- Datos: `reparse.py --recalcular` sobre 2024 en adelante para poblar el campo.
- Malla CMF: recado avisando el campo nuevo.
- `CLAUDE.md`: sección corta sobre `obligaciones` y su frontera con `vigencia`.
