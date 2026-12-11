## 1. Parser

- [x] 1.1 `_OBLIGACION_FECHA` y `_OBLIGACION_RELATIVA` con `_frase_flex()` y `_parse_obligaciones(texto, vigencia, fecha_doc)` en `parser.py`, con el caso NCG 579 en el comentario
- [x] 1.2 Exclusiones: fecha igual a la vigencia, fecha anterior al documento
- [x] 1.3 Plazo relativo anclado a la vigencia del propio PDF (NCG 573), con `calculo`
- [x] 1.4 `parse_pdf` devuelve `obligaciones`; `store.ensamblar_entrada` lo guarda (ausente = vacío)
- [x] 1.5 Comparar contra `HEAD` en los 102 PDF del scratchpad: `vigencia` idéntica en todos; `obligaciones` en las 12 normas del relevamiento y revisar cada otro positivo

## 2. Datos

- [x] 2.1 Recado a la Malla avisando el campo nuevo (`recados/`)
- [x] 2.2 `reparse.py --recalcular --desde 2024-07-01 --dry-run`, luego sin `--dry-run`
- [x] 2.3 Verificar en `data/daily/` que sólo cambió `obligaciones`

## 3. Dashboard

- [x] 3.1 Reemplazo de plazos (B modifica A + texto igual salvo fecha) al renderizar; probar NCG 563/549 y 564/550
- [x] 3.2 Columna `obligaciones` en `revisiones.COLUMNAS` y `revisiones.aplicar`
- [x] 3.3 Hitos `_fuente_vigencia: "obligacion"` en `_hitos_agenda`; tarjeta con rótulo, color y enlace en `_render_ag_tarjeta`; filtro por cuerpo y toggle
- [x] 3.4 Pestaña «Otras obligaciones»: tabla por venir / vencidas, badge de 90 días, salto por `data-clave`
- [x] 3.5 CSS móvil: clase en cada `<td>` y `grid-template-areas`
- [x] 3.6 `dashboard.py` y verificación visual en escritorio y celular

## 4. Cierre

- [x] 4.1 Sección en `CLAUDE.md`: `obligaciones` y su frontera con `vigencia`
- [x] 4.2 Commit y push (previo `git pull`)
