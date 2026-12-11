# CLAUDE.md

Este archivo entrega orientación a Claude Code (claude.ai/code) para trabajar con el código de este repositorio.

## Qué es este proyecto

**Monitoreo Normativo CMF**: un scraper que corre dos veces al día, detecta las
resoluciones normativas nuevas que publica la Comisión para el Mercado
Financiero (CMF) de Chile, extrae su estructura desde los PDF, guarda
diferenciales en JSON por día y arma un dashboard HTML estático para quienes
siguen los cambios regulatorios. El brief que manda sobre qué debe hacer el
producto es `Propuesta - Cambios Normativos.txt`.

Restricciones duras del diseño:
- **Sin LLM y sin base de datos.** El parsing es regex sobre el texto del PDF;
  el estado son archivos JSON versionados en el repo.
- **Sin costos.** GitHub Actions (plan gratuito) y GitHub Pages.
- **Salida diferencial.** El JSON de cada día trae sólo las resoluciones no
  vistas antes (`data/state.json`).

## Dónde vive el conocimiento

**Casi todo patrón regex de `parser.py`, `store.py` y `dashboard.py` tiene la
forma que tiene por un caso real que rompió, y ese caso está escrito en el
comentario de encima.** Antes de tocar un patrón, lee su comentario; si tu
cambio lo contradice, el comentario gana hasta que muestres el documento que lo
desmiente. Si arreglas algo, deja el caso escrito ahí, no acá.

Este archivo cubre lo que no cabe en un comentario: la forma del pipeline, los
contratos entre módulos, los modos de falla silenciosa y los flujos de
operación. Cuando dice «ver `_x()`», el detalle está ahí.

**Antes de afirmar una cifra o una causa** —en código, commit, documentación o
un recado—, contrástala con `data/daily/`. Las cifras de este archivo están
fechadas a propósito: son fotos, no invariantes.

## Estructura del repositorio

Los comandos se corren desde la raíz. Una ruta que empiece con `proyecto/` es
anterior al 30-07-2026, cuando la aplicación vivía en un subdirectorio.

- **`scraper/`**: el pipeline (ver «Arquitectura») y los scripts de
  mantenimiento (`reparse.py`, `relaciones.py`, `revisar.py`, `revisiones.py`).
- **`data/`**: `state.json` (claves vistas y sello de la última consulta),
  `daily/YYYY-MM-DD.json` (diferenciales, bajo la llave `new_entries`) y
  `revisiones.csv` (anotaciones manuales).
- **`docs/index.html`**: lo que sirve GitHub Pages. Es generado; no se edita a
  mano.
- **`openspec/`**: propuestas, diseños y specs de los cambios. Valen como
  registro de diseño; como descripción del sistema manda este archivo.
- **`auditoria/`**: exportes hechos a mano, fuera del pipeline. El útil es
  `descartadas.csv` (filas que `FRASES_CLAVE` rechazó), insumo para decidir qué
  frase agregar al filtro.
- **`otro-a-clasificar.csv`**: las entradas en `"Otro"` agrupadas por acción.
  Es una foto que caduca y no hay script que la regenere.
- **`Mejoras en la página Agenda de Tareas.txt`**: el brief del rediseño de la
  Agenda (agosto de 2026), ya implementado. Sirve para entender la intención
  de esa pestaña.
- **`recados/`** (sin versionar): mensajes con el proyecto hermano **Malla
  CMF**, que consume `data/daily/`. Llegan como `recado-monitoreo-N.md` y se
  responden como `respuesta-monitoreo-N.md`.
- **`pendientes-malla.md`** (sin versionar a propósito): la lista de trabajo
  abierta. Es lo primero que hay que leer al retomar.
- **`.claude/`**: skills y comandos de OpenSpec. `.agent/` y `.gemini/` son las
  mismas skills para otros asistentes y están en `.gitignore`.

**Compromiso con la Malla:** no cambiar nombres ni valores de `fecha_fuente`,
`fecha_listado`, `documento`, `otras_series`, `correcciones`,
`ran_referencias` ni `obligaciones` sin avisar antes por `recados/`.

## Comandos (desde la raíz)

```powershell
pip install -r requirements.txt              # una vez (tzdata es necesario en Windows)
python scraper/main.py                       # corrida diaria: fetch + diff + parse + store + dashboard
python scraper/main.py --from 2024-01-01     # carga histórica desde una fecha
python scraper/dashboard.py                  # regenera sólo docs/index.html, sin red, en segundos
python scraper/reparse.py --dry-run          # qué entradas tocaría un re-parseo
python scraper/reparse.py --recalcular --desde 2026-11-03 --hasta 2026-11-03   # re-parsear un día puntual
python scraper/relaciones.py [--dry-run]     # relaciones_cmf y fecha_listado desde el listado, sin PDF (~1 min)
python scraper/revisar.py [--estado]         # refresca data/revisiones.csv
```

Banderas de `reparse.py`: por defecto toma las entradas con fecha placeholder
desde 2024; `--degradadas` suma las `parsed: False`; `--sin-vigencia` las que
quedaron en `"ver texto"` o `"no especificado"`; `--recalcular` todas las del
rango; `--desde`/`--hasta` mueven el rango y `--todas` lo elimina.

**En Windows, si `python` no se reconoce** (lo intercepta el alias de la
Microsoft Store), usa `py -X utf8` en su lugar; el `-X utf8` evita errores con
las tildes en la consola. Al darle comandos a la persona usuaria en este equipo,
usa `py`.

Python ≥3.10 (CI usa 3.11). **No hay tests.** Para validar un cambio del
parser, compáralo con la versión anterior sobre PDF reales: `git show
HEAD:scraper/parser.py` a un archivo temporal, cárgalo con `importlib` y compara
`parse_pdf()` de ambos. Mide el arrastre sobre los PDF de los últimos dos años
antes de commitear. Para el dashboard basta `dashboard.py`.

**Imports planos:** `main.py` hace `from fetch import …`. Se corre como
`python scraper/main.py`; no lo conviertas en paquete ni crees
`scraper/__init__.py` (se eliminó el 07-08-2026 porque inducía a ese error).

**PDF:** Read no abre PDF en este entorno. Baja el archivo al scratchpad y usa
`parser._extract_text_pdfplumber(bytes)` / `_extract_text_pymupdf(bytes)`, o
pide el texto a la persona usuaria.

## Arquitectura del pipeline

`scraper/main.py` orquesta seis pasos; un cambio normalmente toca uno.

1. **`fetch.fetch_listado(from_date)`**: baja el listado de la CMF, parsea la
   tabla y filtra por `FRASES_CLAVE` (46 frases). La categoría que ve la persona
   la decide después el clasificador, no este filtro.
   - **El filtro prueba todas las celdas de la fila**, no sólo la descripción:
     el título propio y el acuerdo del Consejo dicen cosas distintas (ver
     `_filtrar`).
   - **El calce es `in` literal en mayúsculas**: sin tolerancia a artículo,
     plural ni tilde, por eso la lista lleva variantes explícitas. No lo hagas
     insensible a tildes: entre 2000 y 2017 el listado viene sin tildes y eso
     arrastra ~131 filas antiguas.
   - **Agregar una frase afecta al pasado**: la corrida siguiente ve como nuevas
     todas las filas históricas que calce y les baja el PDF a 2–3 s cada una, sin
     tope. `state.json` se escribe recién en el paso 5, así que un timeout no
     guarda nada y se reintenta igual. Mide el arrastre antes de agregarla.
   - **Falla ruidosa**: sin filas tras los reintentos, `sys.exit(1)`; un 200 sin
     tabla cuenta como intento fallido (`validar` en `_get_con_reintentos`).
2. **`diff.get_nuevas`**: compara con `state.json` y estampa `_key`.
   `state.json` tiene `seen` y `ultima_consulta`; `registrar_consulta()` se
   llama apenas resulta el fetch, antes del corte por «sin novedades», así que
   **`state.json` cambia en cada corrida**. `_save_state` debe reescribir el
   archivo completo: emitir sólo `{"seen": …}` borra `ultima_consulta` y falla
   de forma intermitente.
3. **`fetch.fetch_pdf(url)`**.
4. **`parser.parse_pdf`**: texto con pdfplumber (respaldo PyMuPDF) y regex de
   dominio para `ncg`, `resolucion`, `sesion`, `documento`, `modifica[]`,
   `ran_referencias`, `msi_referencias`, `archivos_afectados`, `vigencia`,
   `obligaciones`, `tema`, `resumen_acciones`, `otras_series` y
   `fecha_documento`.
   - **Toda frase de varias palabras pasa por `_frase()`**, porque los PDF cortan
     línea y un espacio literal no cruza el salto. `_frase_flex()` además tolera
     la falta de tildes. Vale para cualquier comparación de texto, no sólo
     regex: un `in` con espacio literal dejó 11 vigencias inmediatas sin
     reconocer. Excepción: `_DOC_IDENTIDAD`, que bloquea el salto a propósito.
   - **pdfplumber y PyMuPDF no entregan el mismo layout**: una tabla puede
     llegar fila por renglón o celda por renglón. Prueba un patrón nuevo con los
     dos.
5. **`store.ensamblar_entrada(raw, parsed)`**: combina la fila del listado con
   lo parseado. Guarda `resolucion` sólo si el PDF la declara; guarda los campos
   parseados siempre, aunque `parsed` sea False; copia `relaciones_cmf` sólo si
   el `raw` lo trae (así `reparse.py`, que no consulta el listado, no lo borra);
   aplica `store.CORRECCIONES`. `guardar_diferencial` es **idempotente**:
   fusiona por `clave` y lo nuevo pisa lo viejo. Un archivo ilegible se respalda
   como `*.json.corrupt-<timestamp>`.
6. **`dashboard.generar_html()`**: lee todo `data/daily/`, aplica
   `revisiones.aplicar`, **recalcula `tipo_acuerdo`** y escribe
   `docs/index.html`. Es más de la mitad del código porque el HTML/CSS/JS va en
   línea (`_TEMPLATE` y funciones `_render_*`); no hay paso de build.

### Las cinco pestañas del dashboard

- **Agenda de tareas.** Un riel de ±`MESES_AGENDA` meses alrededor de hoy
  (`_calendario_agenda`). La unidad es el **hito**, una fecha en que algo entra a
  regir o vence un plazo de cumplimiento (`_hitos_agenda`), no el documento: dos plazos en meses distintos son
  dos tarjetas. Las vigencias inmediatas se fechan con la publicación
  (`_fechas_vigencia`); sin eso, lo más urgente no aparecía en ninguna vista.
  Las fechas **calculadas** por el parser llevan el rótulo «· calculada»
  (`_ROTULO_FUENTE`, `_calculo_de`).
  - Los meses vacíos se apilan en un mazo, salvo el mes en curso, que es el ancla.
    El riel se centra con `getBoundingClientRect`, no con `offsetLeft`, que
    mide desde el ancestro posicionado.
  - El control del riel se rinde arriba y abajo (`_render_ag_nav`), así que los
    botones van **por clase, nunca por `id`**: con `id` duplicado el JS cablea
    sólo la primera copia y la otra queda muerta sin error.
  - Paneles: cuerpo normativo (filtra el riel), proyectos por mes y
    **`_sin_fecha_agenda`**, los documentos sin fecha de vigencia que el eje no
    puede mostrar (ver «Pendientes»). El rótulo visible es «Sin fecha de
    vigencia»: hasta el 11-12-2026 decía «obligaciones sin fecha» y chocaba con
    «Otras obligaciones», que son plazos *con* fecha.
  - «Último cambio publicado» (`_render_ag_ultimo`) reusa `_render_detalle` y el
    orden de `_render_tabla`: si cambias uno, cambia el otro.
  - El buscador (`_indice_busqueda`) mira **todo el corpus**, no la ventana; si
    no, «no hay cambios para este archivo» sería falso casi siempre.
  - Los plazos de cumplimiento entran al riel como tarjetas «Obligación»
    (`_fuente_vigencia: "obligacion"`, borde punteado), con salto a su fila
    en «Otras obligaciones» y un interruptor para ocultarlas.
- **Otras obligaciones.** `_render_obligaciones`: los plazos por venir y los
  vencidos de los últimos `ANIOS_PENDIENTES` años (ver «Obligaciones»).
- **Cambios relevantes.** `_agrupar_por_cuerpo`, últimos 5 años.
- **Revisión manual.** Los pendientes de `_motivo_pendiente` y el procedimiento
  para anotarlos (`_render_como_anotar`, que **sólo se rinde si hay
  pendientes**: con la lista vacía no aparece en el HTML y no está roto).
- **Listado completo.** Tabla con filtros, detalle expandible y línea de tiempo
  por norma (`_agrupar_por_norma`, mínimo `_TIMELINE_MIN_EVENTOS`), que **sigue
  a la tabla por `data-clave`** en vez de reimplementar el filtrado.
  - **«Norma»** es el documento (`_etiqueta_documento`). **«Norma(s)
    afectada(s)»** son las que modifica o deroga (`_normas_de_columna`). La línea
    de tiempo (`_normas_afectadas`) suma además las que sólo menciona («sólo la
    menciona»); la columna no. Las dos excluyen el propio documento por el par
    tipo+número.
  - Los capítulos de la RAN no van en la columna (decisión de la persona
    usuaria); se ven en el detalle.

### Dos reglas del front-end que se rompen en silencio

- **El estado de un desplegable va en una clase (`.abierto`), nunca en
  `style.display`.** Un `display` en línea le gana a la media query, y en
  celular la fila abierta tiene que ser `block`, no `table-row`.
- **Bajo 640px todas las tablas son tarjetas** (`grid-template-areas`): **cada
  `<td>` necesita clase**, también las que en escritorio no la necesitan. Si
  agregas una columna, dale clase y ubícala en las áreas.

## Modos de falla silenciosa

Ninguno lanza excepción ni deja log en rojo, y todos se parecen a un día
tranquilo. Son el primer lugar donde mirar.

### 1. La fecha placeholder

`fecha` tiene tres fuentes, probadas en orden por `store.ensamblar_entrada`, y
`fecha_fuente` registra cuál ganó: `pdf` (`parser._fecha_encabezado`),
`listado` (columna «Fecha» de la fila, en `fecha_listado`) y `placeholder`
(`YYYY-01-01`). Si fallan el PDF **y** el listado, la entrada cae al 1 de enero y
la actividad reciente se vuelve invisible: **se ve igual que «no hay
novedades»**. Descártalo antes de sospechar del scraping.

- **`fecha` no es la clave.** El placeholder sigue viajando en el `raw` porque
  de él sale `make_key`. `fecha_listado` sólo se acepta si su año coincide con
  el del placeholder.
- Ante la duda, el extractor del PDF devuelve `None`: una fecha plausible y
  errónea es peor que el hueco.
- La fecha del listado **no sirve de base para calcular vigencias**.
- Hay PDF que son sólo imagen y no hay OCR; llevan la fecha del listado con un
  tooltip que lo dice, y `reparse.py` los sigue tomando como candidatos.

### 2. La vigencia inventada

`vigencia` alimenta la Agenda y responde lo que importa: cuándo hay que tener
esto hecho. **Se extrae de la sección de vigencia del PDF (o de la cláusula de
aplicación de un oficio circular) y de ninguna otra parte.** Hasta julio de
2026, al no reconocer la sección se barría el documento y ganaba la primera
fecha, que es la del encabezado: las 126 vigencias fechadas del histórico
repetían la fecha del propio documento. Sin sección, el valor correcto es
`"no especificado"`. **No ensanches la ventana de búsqueda.** `vigencia.fuente`
(`seccion` / `clausula_aplicacion` / `ninguna` / `revision_manual`) permite
auditar el origen.

El hueco correcto no tiene que ser invisible: por eso `"no especificado"`
cuenta como pendiente (ver «Pendientes»).

### 3. `parsed: False` leído como falla del parser

Es un corte por época. La CMF digitalizó alrededor de 2020; lo anterior son
escaneos sin capa de texto o con un OCR incrustado ilegible (`OFICIOCIRCULAR`,
`-0%8~.2~~1`). Desde 2020, casi todo es legible. `parsed: False` significa que
no se sacó nada identificable: ni `ncg`, ni `modifica[]`, ni `documento`. Todo
eso queda fuera de la ventana de 5 años del dashboard. Si aparece un
`parsed: False` reciente, sí es un bug: la NCG 579/2026 lo era por escribir
«N.º».

## La vigencia: antes de tocarla

- **Varios plazos, tres formas.** `_parse_text` las prueba en orden y gana la
  primera que reconozca tramos: viñetas (`_parse_plazos`), excepción con
  «salvo» (`_parse_excepciones`) y oraciones seguidas (`_parse_tramos_prosa`).
  El `inicio` global es el del **primer** tramo.
- **Inmediatez contra tramos.** `_parse_vigencia_global` evalúa la inmediatez
  antes que las fechas: un documento «el número 1 rige desde hoy… los números 2
  al 11 el 1 de diciembre» quedaría sólo como «inmediata» y **la fecha futura,
  que es la que obliga, desaparecería**. Mejorar la inmediatez sin desdoblar
  tramos empeora el Calendario. El dashboard lee los plazos (`_fechas_futuras`).
- **`_parse_tramos_prosa` exige un verbo de entrada en vigor
  (`_VERBO_VIGENCIA`) y topea en `_MAX_TRAMOS_PROSA`.** Sin eso, plazos de
  trámite («tendrán hasta el … para presentar la solicitud») entran al
  Calendario como vigencias.
- **Oficios circulares**: no titulan sección; `_CLAUSULA_APLICACION` y
  `_CLAUSULA_INMEDIATA` se usan sólo a falta de sección, con verbo en futuro y
  fuera de citas. **El presente («entra en vigor») está fuera a propósito**: un
  documento que cita la vigencia de otra norma la transcribe en presente (NCG
  568/2026).
- **Encabezados**, en este orden de preferencia: `_VIGENCIA_HEADING` (la línea
  es sólo el título), `_VIGENCIA_EN_LINEA` («Vigencia: La presente…», exige
  los dos puntos; NCG 579), `_IMPLEMENTACION_HEADING` («Plazo de
  implementación», el de los formularios de reporte; NCG 558) y
  `_TRANSITORIAS_HEADING`. Los tres últimos son respaldo del primero.
- **Una norma puede fijarle la vigencia a otra** (`_vigencias_impuestas`; caso
  canónico NCG 564 sobre la 550). El reverso está en `_clausula_aplicacion`: una
  fecha entre comillas **con sujeto autorreferente** («La presente norma
  rige…») es de la norma que recibe el texto. No basta con estar citada: la
  circular 2317/2022 inserta una transitoria propia. Lo que decide es el sujeto.
- **Un plazo puede venir como regla** («un mes contado desde su publicación») y
  se calcula (`_resolver_plazo_relativo`, rastro en `vigencia.calculo`). No
  contradice la regla de no inventar: calcular lo que el documento **define**
  no es suponer. Dos condiciones fijas: `fecha_base` sale **sólo del PDF**, y el
  plazo cuelga de un verbo de entrada en vigor. Los días hábiles quedan fuera
  porque no hay calendario de feriados.
- **Detectores de cita**: `_en_cita_local` (normas afectadas) y
  `_dentro_de_cita` (cláusula de vigencia) son distintos **a propósito**; el
  porqué está en el comentario de `_clausula_aplicacion`.

Límites conocidos: excepciones en prosa fuera de viñeta (NCG 562/2026), OCR
pegado (NCG 444/2020) y la sustitución del numeral Vigencia de otra norma sin
nombrarla en la misma frase (NCG 448/2020 sobre la 445). Se prefiere el hueco a
la fecha mal atribuida.

### Formatos de fecha

`_FECHA_ALT` y `_resolver_fecha` devuelven la fecha ISO y su **precisión**:
`dia` («1° de julio de 2026», «1° de julio 2023», «el primero de julio»,
«13-07-2021») o `mes` («a partir del mes de diciembre de 2024», normalizada al
día 1). Las formas relativas («en el plazo de un mes…», «el primer día del sexto
mes siguiente…», «del presente año») llevan además `calculo`.

- **Al consumir `vigencia.inicio`, mira `precision` antes de presentarlo como
  día exacto y `calculo` antes de presentarlo como algo que el documento dice.**
- `primero` es el único ordinal que la CMF escribe; no agregues otros por
  simetría.

## Obligaciones: plazos que no son vigencia

`obligaciones` (`parser._parse_obligaciones`) son los plazos de cumplimiento
con **fecha explícita** que fija el documento: «deberán presentar, a más tardar
el 31 de enero de 2027…» (NCG 579/2026). Es la otra cara de la regla de la
vigencia: lo que `_VERBO_VIGENCIA` deja fuera de la vigencia por ser trámite
viene acá. **Ninguno de los dos campos alimenta al otro**; si un cambio hace
que una fecha pase de uno a otro, es un bug.

- Se buscan en todo el texto, también dentro de citas (el texto que inserta
  una modificación es la obligación nueva). Fuera: fechas que ya son vigencia,
  fechas anteriores al documento, plazos recurrentes y plazos desde un hecho.
- Un plazo relativo cuenta sólo si se ancla a algo que el PDF fecha (NCG 565:
  «30 días a contar del 1 de octubre»; NCG 573: «un año desde la entrada en
  vigencia»), y lleva `calculo`.
- **Reemplazo** (`dashboard._marcar_obligaciones`, al renderizar): si B
  modifica o deroga a A y el plazo dice lo mismo salvo la fecha
  (`_SIMILITUD_REEMPLAZO`), se muestra sólo el de B; el de A queda tachado en
  el detalle. Caso canónico: NCG 563 sobre la 549.
- **Sujeto** (`_sujeto_de`, `_sujeto_heredado`): lo que precede al verbo
  modal si abre con artículo; si la oración no lo trae, se hereda de la
  anterior (o de la frase que abre una lista a), b), c)). Las impersonales
  («se deberá») quedan sin sujeto a propósito. Una remisión («las entidades
  de los numerales 4.1 y 4.2») o una lista larga de entidades se corrige a
  mano.
- No cuentan como pendientes. Se corrigen con la columna `obligaciones` de
  `revisiones.csv` (`descartar` o `fecha=texto|sujeto;…`), que no toca la
  vigencia. `revisiones.aplicar` deja en `manual` qué puso la persona
  (`fecha`, `texto`, `sujeto`): la tarjeta dice «anotada» sólo si la fecha es
  manual, y la pestaña distingue «fecha anotada» de «quién anotado». El
  procedimiento está en la propia pestaña, porque «Así se anota» sólo se rinde
  con pendientes.

Al 11-12-2026: plazos en 19 documentos desde julio de 2024.

## Pendientes y revisión manual

**Hay una sola definición de «pendiente»: `dashboard._motivo_pendiente`.** La
usan la celda «documentos sin fecha de vigencia» de la Agenda, el tab «Revisión manual» y
`revisar.py`. Un documento está pendiente si es de los últimos
`ANIOS_PENDIENTES` (2) años, no está anotado y además:

- `archivo`: modifica un archivo del MSI sin fecha (`_requiere_revision`);
- `relativo`: su sección de vigencia quedó en `"ver texto"`;
- `sin_seccion`: no se reconoció ninguna sección ni cláusula de vigencia y no
  hay otra fecha de la que colgarlo.

Hasta el 07-10-2026 eran tres definiciones distintas, la portada y el tab daban
números distintos y el contador parecía pegado. Hasta el 11-12-2026 no existía
`sin_seccion`, y 9 documentos recientes (entre ellos la NCG 583/2026, que
posterga el calendario del capítulo 8-41) no figuraban en ninguna parte. **Si
agregas un motivo, agrégalo a `_motivo_pendiente`** y aparece en los tres
lugares. Ojo: `revisar.py --estado` informa también los ya anotados; el número
de la portada es el de filas sin anotar.

`archivos_afectados` identifica archivos del MSI por código (`C11`, `R06`,
`RDC01`) y **exige la palabra «archivo» delante**: el código suelto se confunde
con capítulos, tablas y campos. Cada archivo se fecha con la viñeta de vigencia
que lo nombra (`_vigencia_de_archivo`).

Antes de concluir que un pendiente requiere criterio humano, **lee su sección
de vigencia entera**: en septiembre de 2026, 21 de 22 pendientes resultaron ser
casos mecánicos. Los que quedan suelen mezclar la vigencia con el ciclo de
reporte. `vigencia.candidatas` (`_fechas_candidatas`) trae las fechas del
cuerpo con su contexto, y se muestran **sólo** como candidatas.

### Anotar a mano: `data/revisiones.csv`

Se edita en Excel (separador `;`, UTF-8 con BOM). La secuencia completa:

```powershell
git pull                             # 1. traer lo que capturó el robot (revisar.py se detiene si la copia está atrasada)
python scraper/revisar.py            # 2. crea o refresca la planilla
# 3. llenar data/revisiones.csv en Excel
python scraper/dashboard.py          # 4. aplica lo anotado
git add data/revisiones.csv docs/index.html
git commit -m "anota la vigencia de …"
git push                             # 5. publica; si lo rechaza: git pull y de nuevo git push
```

Sin el push la anotación existe en el disco y no se ve en el sitio. Si cambia
el flujo, cambia también `_render_como_anotar`, el docstring de `revisar.py` y
este bloque.

La persona llena la **entrada** (`vigencia`, `sin_fecha`, `archivos`, `nota`,
`revisado`); `revisar.py` escribe el **contexto** y nunca pisa lo escrito. El
orden de `revisiones.COLUMNAS` no es cosmético (ver su comentario).

| `vigencia` | significado |
|---|---|
| `2025-11-01` (o `01-11-2025`, `01/11/2025`) | fecha que el documento declara |
| `2025-11` | el documento fija sólo el mes |
| `inmediata` | rige desde su publicación |

- **`inmediata`, no la fecha del propio documento**: la fecha afirmaría que el
  texto la declara. Una revisión de 30 documentos anotó 17 así, por eso
  `rv-ojo` lo explica en el panel.
- **Con vigencia escalonada se anota la fecha más cercana.** La anotación
  reemplaza la vigencia entera, con sus tramos, así que deja un solo hito; si es
  el último, el aviso temprano desaparece. Los tramos posteriores pueden ir en
  `archivos`.
- `sin_fecha: si`: el documento no declara vigencia y tampoco corresponde
  suponer que rige desde la publicación.
- `archivos`: `RDC40=2026-01-01;RDC02=2025-11-01`.
- `obligaciones`: `descartar` o `2027-01-31=texto|sujeto;2027-03-31`;
  reemplaza todos los plazos de cumplimiento del documento, y lo que quede
  vacío conserva lo parseado (`2027-01-31=|Operadores…` corrige sólo el
  sujeto). Una fila con sólo esta
  columna no saca al documento de los pendientes.

Las anotaciones viven **fuera de `data/daily/` a propósito**: `reparse.py` y
`guardar_diferencial` pisan la entrada entera. Se aplican **al renderizar**
(`revisiones.aplicar`), con `fuente: "revision_manual"` y el rótulo «·
confirmada». Si el parser después propone otra fecha, gana la anotación, pero
queda `discrepa` y `generar_html` emite un warning.

## Normas afectadas: de dónde salen

Tres fuentes, que **se completan, no se contienen**. En el dashboard se suman;
ninguna quita lo que dice otra.

1. **El PDF**: `modifica[]` del parser.
2. **El listado**: `relaciones_cmf.modifica_a` / `deroga_a`, leídas por
   `fetch._relaciones_de_fila` desde el `href` de cada enlace. Sólo las
   **salientes**: «Modificada por» envejece con cada norma posterior, y lo
   entrante se obtiene invirtiendo las salientes de las demás entradas. El
   histórico se completa sin PDF con `relaciones.py`. Diseño en
   `openspec/specs/relaciones-listado/spec.md`.
3. **La descripción del listado** (`store.normas_en_descripcion`): es la del
   **acuerdo del Consejo**, no la del documento.

La acción sobre cada norma la decide `_accion_sobre_norma` (PDF → listado →
descripción), con el último verbo **en la misma oración** y sin contar verbos en
pasado (`_VERBO_PASADO`).

Trampas de la descripción:
- **Los `modifica[]` con `fuente: "descripcion_cmf"` guardados tienen bugs
  viejos**; el dashboard los ignora y vuelve a deducir desde la descripción al
  renderizar.
- **Un acuerdo puede aprobar dos documentos** con la misma descripción.
  `_marcar_heredadas` saca de la columna la norma que el documento hermano
  reclama con fuentes propias y la deja en el detalle, bajo «Del mismo acuerdo
  del Consejo». Marcarla en la columna no bastó: se leía como relación.
- **El acuerdo puede hacer más que el documento** (NCG 545 y NCG 157):
  `_marcar_del_acuerdo` pasa al detalle lo que sólo dice la descripción cuando
  el PDF sí aportó normas.
- **Una norma nombrada dentro de una cita no cuenta** (`parser._en_cita_local`).

### Una norma se identifica por tipo y número

Existen la NCG N°519 y la Circular N°519. `modifica[]` lleva `tipo_norma`
(`NCG` / `Circular` / `Oficio Circular`) y `numero_norma`; el rótulo lo arma
**sólo** `store.etiqueta_norma` («Circular N°2110»), y
`dashboard._id_de_etiqueta` lo revierte, así que **el formato del rótulo es un
contrato**. Sin `tipo_norma`, la entrada es anterior a septiembre de 2026 y se
lee como NCG.

- **Separador de miles**: «N°2.110» con `\d+` captura 2.
- **«Oficio Circular» contiene «Circular»**: va primero en la alternancia, y
  `_DESIGNACION_NORMA` usa un lookbehind.
- **La CMF escribe «N°», «Nº» y «N.º»**; un patrón nuevo tiene que aceptar las
  tres.
- **Las series ex-SBIF no son circulares CMF** («Circular N°108 de
  Cooperativas», «N°1 de Empresas Emisoras/Operadoras de Tarjetas de Pago»,
  «N°3.530 Bancos»). Las descartan **juntas** `parser._ENUM_PASO` y
  `store._SERIE_TRAS_MENCION`, y se guardan en `otras_series` con el rótulo de
  `store.serie_canonica`; se muestran con nombre completo en la columna, fuera
  de la línea de tiempo y de los filtros. Las circulares de **otro organismo**
  (UAF, `_SERIES_DE_OTRO_ORGANISMO`) se descartan y no se muestran. «para
  bancos» no es serie.
- **Lo que ningún patrón alcanza** va en `store.CORRECCIONES` (por clave: qué
  quitar de `modifica[]` y qué agregar a `otras_series`). Se aplica al armar la
  entrada, sobrevive al reparse y se propaga al histórico con `relaciones.py`.

### Capítulos de la RAN

`ran_referencias` es una lista de strings `"d-d"`. `_parse_ran` lee tres formas:
la prosa («Capítulo 12-16 de la Recopilación…»), las tablas «Capítulo RAN
Bancos | Hojas de Reemplazo» y los ajustes en viñeta «Capítulo 8-37:» (Circular
2381/2026, 25 capítulos). **No van en `modifica[]`**, que es de normas con tipo y
número.

## Categorías: `tipo_acuerdo` y los filtros

Se producen en dos lugares:

- **`store.TIPO_ACUERDO_MAP`**: regex sobre la descripción normalizada
  (mayúsculas, sin tildes) → `Consulta Pública`, `Postergación de vigencia`,
  `Modificación NCG`, `Nueva Normativa`, `Circular`, más `"Otro"` si ninguna
  calza. Los patrones se escriben sin tildes y tolerantes a artículo y plural.
  `inferir_tipo_acuerdo` devuelve una (la que se graba);
  `inferir_tipos_acuerdo`, todas. «Postergación de vigencia» se lee además en
  el `tema` del PDF (`_POSTERGA_EN_TEMA`), porque la descripción puede no
  nombrarla (NCG 583/2026).
- **`dashboard._tipos_de_entrada`** suma `Derogación`, `Modificación Circular` y
  `Modificación Oficio Circular` desde `_accion_sobre_norma` (la misma función
  que rotula la línea de tiempo, para que no diverjan). La categoría sigue **al
  cuerpo modificado**: una NCG que modifica una circular es «Modificación
  Circular» (`_CATEGORIA_MODIFICA`, una fila por cuerpo).

Las categorías no son excluyentes. «Circular» es *emitir* una;
«Modificación Circular» es *modificar* una existente. `generar_html` las
recalcula al renderizar, así que arreglar un patrón no exige reparsear.
`TIPOS_FILTRO` define los botones y `_render_filtros` **omite los que dan
cero**: «Consulta Pública» no se ve porque las menciones del corpus son
«EXIME DEL TRÁMITE DE CONSULTA PÚBLICA».

**`"Otro"` es la categoría más común y es esperado**: el filtro de captura es
mucho más amplio que las categorías. Es lo primero que hay que revisar cuando
algo aparece mal clasificado.

## Arreglar el parser no arregla los datos

`state.json` impide reprocesar lo visto. Para propagar un arreglo al histórico,
`reparse.py` vuelve a bajar el PDF y reescribe la entrada en su `data/daily/`.
**Usa `--recalcular` cuando el arreglo cambia un campo que ya estaba
poblado**: los demás filtros eligen entradas que *se ven* rotas, y una vigencia
equivocada se ve igual que una correcta. Corre `--dry-run` primero y regenera
el dashboard después. Es lento a propósito (2–3 s entre descargas); no va en el
workflow.

## Contratos de datos

- **Clave**: `make_key(fecha, numero)` → `"2026_0564"`. Cambiarla invalida todo
  el historial. **Una clave `0000_` es una colisión esperando ocurrir**: el diff
  deja pasar una fila por clave, y en septiembre de 2026 eso escondía 5 normas
  nunca capturadas. `diff.get_nuevas` y `store.ensamblar_entrada` avisan; si
  aparece en el log, mira esto primero.
- **Año de la URL**: `ncg_<num>_<año>.pdf`; si la URL no lo trae, se toman las
  columnas «Número» y «Fecha» de la fila (`_fecha_y_numero_desde_columnas`),
  validadas sólo por forma.
- **`documento`**: `{tipo, numero, anio, fuente}`, con `fuente` `pdf` o `url`.
  Nunca es nulo. `anio` va siempre porque el número solo no basta. **No es
  `ncg`**: `ncg` es la primera «NCG N°x» citada en el texto (en circulares,
  casi siempre una cita); se conserva porque decide `parsed`, y el dashboard no
  la usa como norma afectada.
- **`otras_series`**: `[{tipo, numero, serie, accion}]`; las de
  `CORRECCIONES` llevan `fuente: "correccion_manual"` y opcionalmente `alcance`
  (`total` / `parcial`) y `nota`. **`alcance` es el dato; `nota` es texto para
  personas.** Ausente = vacío.
- **`correcciones`**: `[{tipo, numero, motivo}]`, lo que se quitó de
  `modifica[]`.
- **`relaciones_cmf`**: `{modifica_a, deroga_a}`, ítems `{tipo, numero, anio,
  fecha, url}`; lo que no es NCG, circular ni oficio circular lleva nulos y
  `referencia`. Ausente = vacío.
- **`fecha_fuente` / `fecha_listado`**: ver el modo de falla 1.
- **`data/daily/` es disperso**: sólo hay archivo los días con novedades.

## Agendamiento

`.github/workflows/monitoreo.yml` corre `main.py` a las 11:00 y 15:00 UTC y
commitea `data/` y `docs/` a **`main`**. La segunda corrida es una red de
seguridad: la CMF queda inalcanzable de a ratos. El timeout del job (45 min) va
atado al peor caso de `fetch.MAX_REINTENTOS`: si cambias uno, cambia el otro.

- **GitHub atrasa el cron, a veces varias horas.** Mira `gh run list` antes de
  concluir que falló.
- **Hay hasta dos commits `chore: monitoreo` por día, haya o no novedades**,
  porque `ultima_consulta` y la fecha de hoy cambian. Lo que indica una
  resolución nueva es un archivo nuevo en `data/daily/`.
- **Haz `git pull` antes de diagnosticar**: la copia local suele ir decenas de
  commits atrás. Y antes de pushear, porque el robot commitea a la misma rama.
- El workflow llama a `dashboard.py` como paso aparte aunque `main.py` ya lo
  invoca: es a propósito, por las salidas tempranas. No lo saques sin auditar
  todas las rutas de salida de `main.py`.

## Idioma

Código, comentarios y commits en español. La persona usuaria escribe en español
y en inglés: respóndele en el idioma que use.
