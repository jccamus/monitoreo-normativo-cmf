# otras-obligaciones Specification

## Purpose
Plazos de cumplimiento con fecha que las normas de la CMF le fijan a las
entidades fiscalizadas y que no son la entrada en vigor del documento:
inscribirse, presentar antecedentes, adecuar contratos, informar a la
Comisión. Se guardan en el campo `obligaciones`, separado de `vigencia`, y se
muestran en la pestaña «Otras obligaciones» y en el Calendario de la Agenda.

## Requirements
### Requirement: Extracción de obligaciones con fecha explícita
El parser SHALL producir `obligaciones`, una lista de hitos de cumplimiento
`{fecha, precision, texto, sujeto}` (más `calculo` si la fecha sale de una regla) tomados de frases que fijan un
plazo («a más tardar el», «tendrán plazo hasta el») seguidas de una fecha
explícita, y SHALL NOT usar esas fechas para poblar `vigencia`.

#### Scenario: Hitos múltiples
- **WHEN** se parsea la NCG 579/2026
- **THEN** `obligaciones` contiene 2027-01-31, 2027-03-31 y 2027-05-31, cada una con su oración
- **AND** `vigencia` es la misma que sin este cambio

#### Scenario: Plazo sin fecha explícita
- **WHEN** el documento dice «a más tardar el quinto día hábil siguiente a cada elección»
- **THEN** no se agrega ninguna obligación

#### Scenario: Fecha ya presente en la vigencia
- **WHEN** la fecha del plazo coincide con un inicio o tramo de `vigencia`
- **THEN** no se agrega como obligación

#### Scenario: Antecedente citado
- **WHEN** el documento transcribe un plazo de otra norma anterior a su propia fecha (NCG 524 sobre la 494)
- **THEN** no se agrega

### Requirement: Obligaciones en el Calendario
La Agenda SHALL mostrar cada obligación por venir dentro de la ventana como una
tarjeta en su mes, con el rótulo «Obligación» y un estilo distinto del de las
vigencias, y con un enlace que abre la pestaña «Otras obligaciones» en esa
fila.

#### Scenario: Enlace a la pestaña
- **WHEN** la persona pulsa «ver en Otras obligaciones» en la tarjeta de la NCG 579
- **THEN** se activa la pestaña y la vista se desplaza a la fila de esa norma

#### Scenario: Ocultar obligaciones
- **WHEN** la persona desactiva «mostrar obligaciones» en la Agenda
- **THEN** el Calendario muestra sólo vigencias

### Requirement: Pestaña Otras obligaciones
El dashboard SHALL tener una pestaña «Otras obligaciones» con las
obligaciones de los últimos `ANIOS_PENDIENTES` años, separadas en «Por venir»
y «Vencidas», ordenadas por fecha, con norma, texto y sujeto; bajo 640px SHALL
mostrarse como tarjetas.

#### Scenario: Vencidas plegadas
- **WHEN** hoy es 2026-12-11
- **THEN** la NCG 568 (2026-08-01) aparece en «Vencidas» y la NCG 579 en «Por venir»

### Requirement: Plazo reemplazado por una norma posterior
El dashboard SHALL mostrar sólo la obligación de B, e indicar en el detalle de
A que su plazo fue reemplazado, cuando una norma B modifica a una norma A y una
obligación de B tiene el mismo texto que una de A salvo la fecha.

#### Scenario: NCG 563 sobre la 549
- **WHEN** la 549 fija 2027-02-01 y la 563, que la modifica, fija 2027-04-01 para el mismo texto
- **THEN** el Calendario y la pestaña muestran sólo 2027-04-01, atribuido a la NCG 563

#### Scenario: Textos distintos
- **WHEN** B modifica a A pero los textos de las obligaciones difieren
- **THEN** se muestran ambas

### Requirement: Corrección manual de obligaciones
`revisiones.csv` SHALL permitir descartar o reemplazar las obligaciones de una
entrada, y la anotación SHALL aplicarse al renderizar y prevalecer sobre lo
parseado.

#### Scenario: Descartar
- **WHEN** la columna `obligaciones` de una clave dice `descartar`
- **THEN** esa entrada no aporta obligaciones al Calendario ni a la pestaña

