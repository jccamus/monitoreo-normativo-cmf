## Context

`vigencia` responde «desde cuándo rige»; la Agenda se arma sólo con eso. Los
plazos de trámite («tendrán hasta el … para presentar») se excluyen de la
vigencia con `_VERBO_VIGENCIA` y `_MAX_TRAMOS_PROSA` (caso NCG 524), y esa
frontera tiene que mantenerse. El resultado es que las tareas con fecha que no
son vigencia quedan sin vista. La persona usuaria pidió verlas en el Calendario
**y** en una pestaña propia, enlazadas, porque la DGTI necesita una vista de
trabajo y a la vez todo lo que vence en un mes debe verse en un solo lugar.

Relevamiento (11-12-2026, 102 PDF desde 2024-12): hitos con fecha explícita en
NCG 515, 533, 549, 550, 555, 559, 563, 564, 565, 568, 573 y 579. Las frases son
casi siempre «a más tardar el <fecha>» y «tendrán plazo hasta el <fecha>».

## Goals / Non-Goals

**Goals:**
- Extraer hitos únicos con fecha explícita, con el texto que los contiene.
- Mostrarlos en el Calendario, distinguibles de las vigencias, con enlace a la
  pestaña «Otras obligaciones».
- Mostrar sólo el plazo vigente cuando una norma posterior lo cambia.

**Non-Goals:**
- Obligaciones recurrentes (cada año, cada semestre) y las que corren desde un
  hecho (elección, garantía, comunicación de la CMF).
- Plazos en días hábiles (no hay calendario de feriados).
- Asignar responsables o marcar tareas como hechas: el sitio es estático.
- Tocar `vigencia` o el conteo de pendientes.

## Decisions

**1. Campo propio `obligaciones`, no un tramo de `vigencia`.**
`[{fecha, precision, texto, sujeto, calculo?}]`. `texto` es la oración (recortada
a ~300 caracteres) y `sujeto` lo que precede al verbo modal si abre con
artículo; si la oración no lo trae, se hereda de la anterior o de la frase que
abre la lista (`_sujeto_heredado`, agregado al implementar); las impersonales
quedan nulas. Alternativa descartada: tramos con `tipo: "obligacion"`
dentro de `vigencia` — rompería la regla de no contaminar la vigencia y a todo
consumidor que lea `vigencia.plazos`, incluida la Malla.

**2. Disparadores estrechos y fecha explícita obligatoria.**
`_frase()` sobre «a más tardar (el)», «tendrán plazo hasta el», «plazo máximo
hasta el», seguidas **inmediatamente** de una fecha que `_resolver_fecha`
entienda. Una fecha relativa sólo cuenta si cuelga de algo que el propio PDF
fecha (NCG 573: «un año contado desde la entrada en vigencia» con vigencia
2027-08-11), con `calculo` como en la vigencia. Se prefiere el hueco a una
obligación mal fechada.

**3. Exclusiones.**
- ~~Dentro de una cita~~ (descartado al implementar): `_en_cita_local`
  marcaba los tres hitos de la NCG 579, y el texto citado que inserta una
  modificación (NCG 554, 563, 564) es justamente la obligación nueva. Los
  antecedentes citados los saca el filtro de fecha.
- Fecha igual a un `inicio`/plazo de la propia `vigencia` → fuera (ya se ve).
- Fecha anterior a la del documento → fuera (es un antecedente).

**4. Reemplazo de plazos.**
Si B modifica a A (`modifica[]` o `relaciones_cmf`) y una obligación de B tiene
el mismo texto que una de A salvo la fecha (comparación normalizada, fechas
quitadas), la de A se marca `reemplazada_por: B` al renderizar y no se muestra
en el Calendario. Se calcula en el dashboard, no se guarda: así sobrevive al
reparse y a normas futuras. Alternativa descartada: `CORRECCIONES` a mano — no
escala y la NCG 563/564 ya muestra el patrón.

**5. Calendario + pestaña.**
Las obligaciones entran a `_hitos_agenda` como hitos con
`_fuente_vigencia: "obligacion"` y el plazo en `_obligacion`:
la tarjeta lleva rótulo «Obligación», un color propio (distinto de vigencia y
de «calculada») y el enlace «ver en Otras obligaciones», que activa la pestaña
y hace scroll a la fila por `data-ob` (`clave|fecha`). El filtro por cuerpo
normativo del riel también las filtra, y el interruptor «Mostrar obligaciones»
las oculta del riel y de la lista «Más allá de N meses», donde llevan el mismo
rótulo y enlace.

**6. Pestaña «Otras obligaciones».**
Tabla: fecha · norma · qué hay que hacer (texto) · sujeto. Dos grupos: «Por
venir» y «Vencidas» (últimos 2 años, plegado). Bajo 640px, tarjetas con
`grid-template-areas` y clase en cada `<td>`. Badge con el número por venir en
los próximos 90 días.

**7. Corrección manual.**
`revisiones.csv` gana una columna `obligaciones` con `descartar` o
`2027-01-31=texto|sujeto;…` para reemplazar (lo vacío conserva lo parseado).
Se aplica al renderizar, igual que la vigencia, y registra en `manual` qué
puso la persona para rotular «fecha anotada» distinto de «quién anotado». El
procedimiento vive en la propia pestaña.

## Risks / Trade-offs

- [Falsos positivos: «a más tardar el» en plazos de un informe periódico] →
  la fecha tiene que ser explícita y única; revisar el relevamiento completo
  antes de publicar y medir el arrastre contra la lista de 12 normas.
- [Reemplazo mal detectado entre normas con textos parecidos] → exige relación
  de modificación explícita **y** texto igual; si no, se muestran ambas.
- [Campo nuevo en el contrato con la Malla] → recado antes del reparse; el
  campo es aditivo y ausente = vacío.
- [Ruido en el Calendario] → color propio y toggle para ocultarlas.

## Migration Plan

1. Parser + store; comparar contra `HEAD` en los 102 PDF.
2. `reparse.py --recalcular --desde 2024-12-01` (lento, local).
3. Dashboard; verificación visual en escritorio y celular.
4. Recado a la Malla; commit y push.
Rollback: revertir el commit; el campo extra en `data/daily/` es inocuo.

## Open Questions

- ~~¿Vencidas de más de un año?~~ Resuelto: últimos `ANIOS_PENDIENTES` años;
  re-parseo desde 2024-07-01 para alcanzar las NCG 515, 520 y 524.
- ¿Conviene que una obligación por venir sin anotar cuente como pendiente? Por
  ahora no: no hay hueco que llenar, la fecha ya está.
