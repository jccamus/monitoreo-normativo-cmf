import json
import logging
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

# El número tiene que venir precedido de la designación del cuerpo normativo
# para contar como norma. Antes esto era `N[°o]\s*(\d+)`, que capturaba
# cualquier "N° x" de la descripción del listado — y la descripción nombra
# circulares, oficios, leyes y decretos con exactamente esa misma forma. Así,
# "LEY N° 18490" producía una «NCG N°20285». Sobre el histórico eran 244 normas
# en la línea de tiempo donde hay 60, con números que no existen: la NCG más
# alta es la 570.
#
# La designación ahora además **elige el tipo** en vez de sólo habilitar la
# captura. Hasta septiembre de 2026 sólo se reconocían NCG, así que una
# circular que modifica otra circular —la 2377/2026 sobre la 2.110— quedaba sin
# ninguna norma afectada. OFICIO CIRCULAR va antes que CIRCULAR porque la
# alternancia devuelve la primera que calce.
#
# El N° es opcional porque el listado escribe tanto "NCG N°306" como "NCG 306",
# CARACTER va sin tilde porque las descripciones vienen en mayúsculas sin
# acentuar, y el número admite el separador de miles porque las circulares se
# nombran "CIRCULAR N°2.110" (con `\d+` el número capturado era 2).
_NORMA_EN_DESC = re.compile(
    r"(NORMAS?\s+DE\s+CAR[ÁA]CTER\s+GENERAL|NCG"
    r"|OFICIOS?\s+CIRCULAR(?:ES)?|CIRCULAR(?:ES)?)"
    r"\s*(?:N[°oº]\s*)?(\d[\d.]*\d|\d)",
    re.IGNORECASE,
)


def etiqueta_norma(tipo: str, numero: int) -> str:
    """Rótulo de una norma afectada: «NCG N°550», «Circular N°2110».

    El tipo va en el rótulo porque el número solo no identifica nada: existen
    la NCG N°519 y la Circular N°519, y son documentos distintos. El dashboard
    agrupa la línea de tiempo por este rótulo.
    """
    return f"{tipo} N°{numero}"


def _tipo_cuerpo(texto: str) -> str:
    """Cuerpo normativo capturado → el tipo con que se rotula la norma."""
    t = " ".join(texto.upper().split())
    if t.startswith("OFICIO"):
        return "Oficio Circular"
    if t.startswith("CIRCULAR"):
        return "Circular"
    return "NCG"


def normas_en_descripcion(descripcion: str) -> list[tuple[str, int]]:
    """Normas nombradas en la descripción del listado, con su tipo y sin repetir.

    Pública porque el dashboard la usa para reparar el histórico al renderizar:
    las entradas guardadas con `fuente: "descripcion_cmf"` traen defectos que
    ya están corregidos acá, y la descripción viaja dentro de la entrada. Que
    las dos capas deduzcan con el mismo patrón es justamente el punto — antes
    eran dos regex parecidos en módulos distintos, listos para divergir.
    """
    vistas: dict[tuple[str, int], None] = {}
    for m in _menciones_en_descripcion(descripcion or ""):
        vistas[(_tipo_cuerpo(m.group(1)), int(m.group(2).replace(".", "")))] = None
    return list(vistas)


# Lo que sigue o precede a una mención y la saca de la numeración CMF. La
# NCG 469/2022 describe «DEROGA NORMA DE CARÁCTER GENERAL N° 330, CIRCULAR
# N°3.530 BANCOS (CIRCULAR N° 147 DE COOPERATIVAS Y LA CIRCULAR N° 62 DE
# FILIALES), CARTA CIRCULAR N°2 DEL 2012 BANCOS […]»: de esas, sólo la 330 es
# una norma de la CMF. Las demás son series de la ex-SBIF con numeración
# propia, y rotularlas «Circular N°3530» o «Circular N°2» le atribuye la
# derogación a otro documento —o a uno que no existe: la numeración de
# circulares CMF no llega a 3.530—. La descripción de la circular 2361/2025
# agrega tres series más: «DE EMPRESAS OPERADORAS», «DE EMPRESAS EMISORAS» y
# «DE SOCIEDADES DE APOYO AL GIRO».
#
# Y dos más del 30-09-2026: la NCG 537/2025 modifica «LA CIRCULAR N°1 PARA
# EMPRESAS EMISORAS DE TARJETAS DE PAGO NO BANCARIAS» —con «para» y no «de»—,
# y la circular 2368/2026 se ajusta a «LA CIRCULAR N° 62 DE LA UNIDAD DE
# ANÁLISIS FINANCIERO», que no es una serie ex-SBIF sino otro organismo. Las
# dos figuraban como la Circular N°1 y la Circular N°62 de la CMF.
#
# Es la misma regla que aplica el parser en `_ENUM_PASO`, y las dos listas
# tienen que coincidir. «para Emisores» es serie y «para bancos» no, porque la
# CMF titula así sus propias circulares («Circular N°2.364 para bancos»).
_SERIE_TRAS_MENCION = re.compile(
    r"\s*(?:,?\s*DEL?\s+\d{4}\s*)?"
    r"(?:(?:DE\s+)?(?:BANCOS|COOPERATIVAS|FILIALES|AUDITORES\s+EXTERNOS"
    r"|EMPRESAS\s+(?:OPERADORAS|EMISORAS)|SOCIEDADES\s+DE\s+APOYO"
    r"|LA\s+UNIDAD\s+DE\s+AN[AÁ]LISIS\s+FINANCIERO|LA\s+UAF)"
    r"|PARA\s+(?:EMISORES|EMPRESAS\s+EMISORAS))\b",
    re.IGNORECASE,
)
# El texto de la serie tal como lo escribe la CMF → cómo se rotula. Las claves
# cubren las alternativas de `parser._ENUM_PASO` (grupo `serie`) y de
# `_SERIE_TRAS_MENCION`, en minúsculas. Si agregas una serie allá, agrégala acá.
# Vive acá y no en el parser porque la usan las dos deducciones.
_SERIES_ROTULO = (
    ("cooperativas", "de Cooperativas"),
    ("bancos", "de Bancos"),
    ("filiales", "de Filiales"),
    ("auditores externos", "de Auditores Externos"),
    ("empresas operadoras", "de Empresas Operadoras de Tarjetas de Pago"),
    ("empresas emisoras", "de Empresas Emisoras de Tarjetas de Pago"),
    ("emisores", "de Empresas Emisoras de Tarjetas de Pago"),
    ("sociedades de apoyo", "de Sociedades de Apoyo al Giro"),
    ("unidad de análisis financiero", "de la UAF"),
    ("unidad de analisis financiero", "de la UAF"),
    ("uaf", "de la UAF"),
)


def serie_canonica(texto: str) -> str:
    """«de COOPERATIVAS», «para Emisores» → «de Cooperativas», «de Empresas Emisoras…»."""
    t = " ".join(texto.lower().split())
    for clave, rotulo in _SERIES_ROTULO:
        if clave in t:
            return rotulo
    return texto


_CARTA_ANTES = re.compile(r"CARTA\s+$", re.IGNORECASE)


def series_en_descripcion(descripcion: str) -> list[dict]:
    """Las menciones que `_menciones_en_descripcion` descarta por serie, con ella.

    La contracara de `normas_en_descripcion`: la «CIRCULAR N°1 PARA EMPRESAS
    EMISORAS DE TARJETAS DE PAGO NO BANCARIAS» que modifica la NCG 537/2025 no
    es la Circular N°1 de la CMF, pero el documento sí la modifica. Mismo
    formato que `parser._normas_de_otra_serie`, sin la acción, que el dashboard
    decide con `_accion_sobre_norma` como para cualquier otra mención.
    """
    vistas: dict[tuple[str, int, str], None] = {}
    for m in _NORMA_EN_DESC.finditer(descripcion or ""):
        s = _SERIE_TRAS_MENCION.match(descripcion, m.end())
        if not s or _CARTA_ANTES.search(descripcion[max(0, m.start() - 12):m.start()]):
            continue
        vistas[(_tipo_cuerpo(m.group(1)), int(m.group(2).replace(".", "")),
                serie_canonica(s.group(0)))] = None
    return [{"tipo": t, "numero": n, "serie": s} for t, n, s in vistas]


def _menciones_en_descripcion(descripcion: str):
    """Menciones de `_NORMA_EN_DESC` que son normas de la CMF."""
    for m in _NORMA_EN_DESC.finditer(descripcion):
        if _SERIE_TRAS_MENCION.match(descripcion, m.end()):
            continue
        if _CARTA_ANTES.search(descripcion[max(0, m.start() - 12):m.start()]):
            continue
        yield m


# Verbos que gobiernan cada mención, para atribuirle su propia acción.
_DEROGA_VERBO = re.compile(r"DEROGA\w*", re.IGNORECASE)
_MODIFICA_VERBO = re.compile(r"MODIFIC\w*", re.IGNORECASE)

logger = logging.getLogger(__name__)

DAILY_DIR = Path(__file__).parent.parent / "data" / "daily"

def normalizar(texto: str) -> str:
    """Mayúsculas, sin tildes y con los espacios colapsados.

    Las descripciones del listado llegan de las dos formas —`CARÁCTER` y
    `CARACTER`, con saltos de línea y espacios dobles— porque abarcan
    décadas de capturas distintas. Comparar sobre el texto crudo hace que
    el mismo caso caiga en categorías distintas según cómo se tipeó.
    """
    desc = unicodedata.normalize("NFD", (texto or "").upper())
    return " ".join("".join(c for c in desc if unicodedata.category(c) != "Mn").split())


# Patrones (ya normalizados: MAYÚSCULAS, sin tildes) → categoría. El orden
# manda: gana el primero que calce.
#
# Eran frases literales que se buscaban con `in` sobre el texto crudo, y por
# eso el artículo y las tildes decidían la categoría: la clave decía
# "MODIFICA LA NORMA DE CARÁCTER GENERAL" y las 35 descripciones que escriben
# "MODIFICA NORMA DE CARACTER GENERAL N°507" —sin «la», sin tilde— no calzaban
# y caían al centinela "Otro". El filtro «Modificación NCG» del dashboard
# mostraba 37 entradas donde hay 72.
#
# Sigue habiendo asimetría con `fetch.FRASES_CLAVE` (~35 frases de captura
# contra 5 categorías), así que "Otro" continúa siendo el caso mayoritario;
# eso es una decisión de clasificación pendiente, no un defecto de este calce.
TIPO_ACUERDO_MAP = {
    r"APRUEBA\s+(?:LA\s+)?CONSULTA\s+PUBLICA": "Consulta Pública",
    # "Prórroga Consulta Pública" se eliminó: venía del brief y en 607
    # resoluciones no hay ninguna que posponga un plazo, así que su filtro sólo
    # podía vaciar la tabla. El botón correspondiente salió de
    # `dashboard.TIPOS_FILTRO`; reponer uno exige reponer el otro.
    # Postergar la entrada en vigencia de una norma es mover una fecha de
    # cumplimiento, que es exactamente lo que este panel existe para seguir.
    # Estaba invisible: no hay frase de captura para esto —entran por
    # "APRUEBA LA CIRCULAR QUE" o "MODIFICA LA NORMA…"— y ninguna categoría lo
    # nombraba, así que caían en "Modificación NCG" u "Otro". Ojo: no es la
    # antigua "Prórroga Consulta Pública", que postergaba el plazo de una
    # consulta y de la que no hay ni un caso en 607 resoluciones.
    r"(?:POSTERG\w*|POSPON\w*|PRORROG\w*)\s+(?:LA\s+|SU\s+|EL\s+)?"
    r"(?:ENTRADA\s+EN\s+)?(?:VIGENCIA|APLICACION|PLAZO)": "Postergación de vigencia",
    # `MODIFIC\w*` y el conector opcional cubren la nominalización: la CMF
    # escribe tanto "MODIFICA LA NORMA DE CARÁCTER GENERAL N°209" como
    # "APRUEBA MODIFICACIONES **A** LA NORMA DE CARÁCTER GENERAL N°209", y con
    # `MODIFICA\s+` la segunda no calzaba —el patrón exigía un espacio donde
    # va la "C" de MODIFICACIONES—.
    r"MODIFIC\w*\s+(?:A\s+|AL\s+)?(?:LA\s+|LAS\s+)?"
    r"(?:NORMAS?\s+DE\s+CARACTER\s+GENERAL|NCG)\b": "Modificación NCG",
    r"APRUEBA\s+(?:LA\s+)?NUEVA\s+NORMATIVA": "Nueva Normativa",
    r"EMITE\s+(?:LA\s+)?CIRCULAR": "Circular",
}

_TIPO_ACUERDO_RX = tuple(
    (re.compile(patron), tipo) for patron, tipo in TIPO_ACUERDO_MAP.items()
)


# La postergación también se lee en el `tema` del PDF, porque la descripción
# del listado a veces no la nombra: la NCG 583/2026 «AJUSTA LAS DISPOSICIONES
# TRANSITORIAS DEL CAPÍTULO 8-41» y su tema dice «postergando calendario de
# implementación de la fórmula de pago mínimo». No se agregó «ajusta las
# disposiciones transitorias» a `TIPO_ACUERDO_MAP`: ajustar una transitoria no
# siempre es postergar. Exige el objeto (calendario, vigencia, plazo…): la
# Circular 2336/2023 «pospone el término de exigencia del archivo C40», que
# extiende una vigencia en vez de postergarla, queda fuera. Medido el
# 11-12-2026 sobre todo `data/daily/`: sólo cambia la 583.
_POSTERGA_EN_TEMA = re.compile(
    r"(?:POSTERG\w*|POSPON\w*|PRORROG\w*)\s+(?:LA\s+|SU\s+|EL\s+)?"
    r"(?:ENTRADA\s+EN\s+)?(?:VIGENCIA|APLICACION|PLAZO|CALENDARIO|IMPLEMENTACION)")


def inferir_tipos_acuerdo(descripcion: str, tema: str | None = None) -> list[str]:
    """Todas las categorías que calzan, no sólo la primera.

    Las categorías no son excluyentes y hay documentos que hacen varias cosas
    a la vez: la NCG 532/2025 modifica la NCG N°365 y la Circular N°1998 y
    deroga la Circular N°1333. Con una sola etiqueta ganaba la primera del
    orden y el documento desaparecía de los otros filtros — quedaba invisible
    justo para quien buscara por el criterio equivocado.

    Ojo: esto lee la descripción del listado, y cuando un acuerdo del Consejo
    aprueba dos documentos los dos la comparten. El ejemplo que había acá, la
    circular 2370/2026 «que emite una circular y modifica las NCG N°303 y
    N°451», era justamente eso: las NCG las modifica la NCG 561, aprobada en
    el mismo acuerdo. El dashboard lo separa en `_marcar_heredadas`.
    """
    desc = normalizar(descripcion)
    tipos = [tipo for rx, tipo in _TIPO_ACUERDO_RX if rx.search(desc)]
    if (tema and "Postergación de vigencia" not in tipos
            and _POSTERGA_EN_TEMA.search(normalizar(tema))):
        tipos.insert(0, "Postergación de vigencia")
    return tipos or ["Otro"]


def inferir_tipo_acuerdo(descripcion: str, tema: str | None = None) -> str:
    """La categoría principal: la primera que calza, para el campo guardado."""
    return inferir_tipos_acuerdo(descripcion, tema)[0]



# El nombre del PDF identifica el documento: `ncg_544_2025.pdf`,
# `cir_2332_2023.pdf`, `ofc_141_2001_01.pdf`, `ofc_6.016_1999.pdf`. Es la misma
# convención de la que sale la clave (`fetch._fecha_y_numero_desde_url`), sin
# la restricción a 20XX, que allá existe para no confundir un número con un
# año y acá no hace falta porque el patrón exige los tres segmentos.
_DOC_EN_URL = re.compile(r"/(ncg|cir|ofc)_(\d[\d.]*)_(\d{4})(?:_\d+)?\.pdf", re.IGNORECASE)
_TIPO_EN_URL = {"ncg": "NCG", "cir": "Circular", "ofc": "Oficio Circular"}


def documento_desde_url(url: str | None) -> dict | None:
    """{tipo, numero, anio} desde el nombre del PDF, o None si no lo trae."""
    m = _DOC_EN_URL.search(url or "")
    if not m:
        return None
    return {"tipo": _TIPO_EN_URL[m.group(1).lower()],
            "numero": int(m.group(2).replace(".", "")), "anio": int(m.group(3))}


def completar_documento(entrada: dict) -> None:
    """`documento` con año y fuente; si el PDF no lo identificó, desde la URL.

    Hasta el 01-10-2026, 447 de 680 entradas llevaban `documento: null` —casi
    todas escaneos anteriores a 2020, en que el parser no lee nada— aunque las
    447 lo traen en el nombre del PDF. El dashboard ya lo rotulaba desde ahí
    (`_etiqueta_documento`), pero el dato no estaba en el JSON, y la Malla CMF,
    que sólo toma las entradas que identifican su documento, las perdía todas.

    **El año va siempre.** Los oficios circulares anteriores al 15-02-2001 se
    numeraban por año, y seis circulares de 1979-1980 repiten número con otras
    de 2000-2001: sin el año, `(tipo, número)` no identifica esos documentos.

    `fuente` dice de dónde salió: `pdf` (el parser lo leyó en el documento) o
    `url` (el nombre del archivo). Si las dos fuentes discrepan manda el PDF y
    queda un aviso: el nombre del archivo lo escribe quien lo sube.
    """
    desde_url = documento_desde_url(entrada.get("url_documento"))
    doc = entrada.get("documento")
    # Idempotente: un documento que ya vino de la URL se vuelve a deducir de
    # ella. Sin esta rama, la segunda pasada de `relaciones.py` lo leía como
    # identificado por el PDF y lo rotulaba `fuente: "pdf"` —las 447 entradas,
    # en la prueba del 01-10-2026—.
    if doc and doc.get("fuente") == "url":
        if desde_url:
            entrada["documento"] = {**desde_url, "fuente": "url"}
        return
    if doc and doc.get("tipo") and isinstance(doc.get("numero"), int):
        nuevo = {"tipo": doc["tipo"], "numero": doc["numero"], "fuente": "pdf"}
        if doc.get("anio"):
            nuevo["anio"] = doc["anio"]
        if desde_url:
            if (desde_url["tipo"], desde_url["numero"]) == (nuevo["tipo"], nuevo["numero"]):
                nuevo.setdefault("anio", desde_url["anio"])
            else:
                logger.warning("%s: el PDF dice %s y la URL %s; se deja el del PDF",
                               entrada.get("clave"), etiqueta_norma(nuevo["tipo"], nuevo["numero"]),
                               etiqueta_norma(desde_url["tipo"], desde_url["numero"]))
        # Los enlaces `ver_sgd.php?…` no traen nombre de archivo (NCG 498 a 500
        # y circulares 2340 y 2342 de 2023). Su clave sí trae año, sacado de la
        # fila del listado; se usa sólo si el número de la clave es el mismo.
        clave = entrada.get("clave") or ""
        if "anio" not in nuevo and re.fullmatch(r"\d{4}_\d+", clave) \
                and int(clave[5:]) == nuevo["numero"] and not clave.startswith("0000"):
            nuevo["anio"] = int(clave[:4])
        entrada["documento"] = nuevo
    elif desde_url:
        entrada["documento"] = {**desde_url, "fuente": "url"}


# Correcciones a mano: normas que el parser rotula como normas CMF y son de una
# serie ex-SBIF con numeración propia, en las dos formas que ningún patrón
# alcanza —el calificativo al final de una lista larga y la serie que sólo se
# deduce del contexto—. Vivían en el dashboard (`_CORRECCIONES_NORMA`,
# `_SERIES_A_MANO`) y por eso no llegaban a los datos: la Malla CMF tuvo que
# copiar la tabla, y dos copias terminan divergiendo. Desde el 01-10-2026 se
# aplican al armar la entrada (`aplicar_correcciones`), así que sobreviven a un
# reparse y quedan en el JSON:
#
# - `quitar`: (tipo, número, motivo). Sale de `modifica[]` y queda en
#   `correcciones` con su motivo, que el dashboard muestra y usa para no
#   volver a deducirla de la descripción.
# - `series`: (tipo, números, serie, acción, alcance, nota). Entra a
#   `otras_series` con `fuente: "correccion_manual"`.
#
# `alcance` dice si una derogación es `"total"` o `"parcial"`, y es `None`
# cuando no aplica (una modificación) o no se verificó. Lo pidió la Malla CMF
# el 01-10-2026: una norma derogada en parte sigue vigente, y deducirlo
# buscando «en parte» en `nota` —texto libre, para personas— se rompe con la
# primera redacción distinta («parcialmente», «el numeral 3»). `nota` se queda
# como el texto que muestra el dashboard; el dato que lee un programa es éste.
#
# Verificado en el PDF de cada documento el 30-09-2026.
CORRECCIONES: dict[str, dict] = {
    "2026_0567": {
        "quitar": [
            ("Circular", 98, "Es la Circular N°98 de Cooperativas (serie ex-SBIF), no la "
             "Circular N°98 de la CMF: la NCG 567 deroga «las circulares N°98, 100, 112 […] "
             "aplicables a las cooperativas»."),
            ("Circular", 108, "Es la Circular N°108 de Cooperativas (serie ex-SBIF), no la "
             "Circular N°108 de la CMF, y la NCG 567 deroga sólo «determinadas disposiciones»."),
        ],
        "series": [
            ("Circular", [98, 100, 112, 116, 123, 126, 134, 142], "de Cooperativas", "deroga",
             "total", None),
            ("Circular", [108], "de Cooperativas", "deroga", "parcial", "en parte"),
        ],
    },
    "2025_0534": {
        "quitar": [
            ("Circular", 12, "Es la Circular N°12 de 2010 de Auditores Externos (serie "
             "ex-SBIF), no la Circular N°12 de la CMF."),
        ],
        "series": [
            ("Circular", [12], "de Auditores Externos", "modifica", None, None),
        ],
    },
}


def aplicar_correcciones(entrada: dict, verificar: bool = False) -> None:
    """Aplica `CORRECCIONES` a la entrada. Idempotente.

    Con `verificar`, que se usa al armar la entrada desde un parseo fresco,
    avisa si una norma a quitar ya no la produce ninguna fuente: la corrección
    sobra y conviene retirarla de la tabla.
    """
    c = CORRECCIONES.get(entrada.get("clave") or "")
    if not c:
        return
    quitar = {(t, n): motivo for t, n, motivo in c.get("quitar", [])}
    if verificar:
        presentes = {((m.get("tipo_norma") or "NCG"), m.get("numero_norma"))
                     for m in entrada.get("modifica") or []}
        presentes |= set(normas_en_descripcion(entrada.get("descripcion_cmf") or ""))
        for t, n in quitar:
            if (t, n) not in presentes:
                logger.warning("Corrección a mano de %s (%s) ya no corrige nada: ninguna "
                               "fuente produce esa norma — revisar `CORRECCIONES`",
                               entrada.get("clave"), etiqueta_norma(t, n))
    entrada["modifica"] = [m for m in entrada.get("modifica") or []
                           if ((m.get("tipo_norma") or "NCG"), m.get("numero_norma")) not in quitar]
    entrada["correcciones"] = [{"tipo": t, "numero": n, "motivo": motivo}
                               for (t, n), motivo in quitar.items()]
    manuales = [
        {"tipo": t, "numero": n, "serie": serie, "accion": accion,
         **({"alcance": alcance} if alcance else {}),
         **({"nota": nota} if nota else {}), "fuente": "correccion_manual"}
        for t, numeros, serie, accion, alcance, nota in c.get("series", []) for n in numeros
    ]
    claves = {(x["tipo"], x["numero"], x["serie"]) for x in manuales}
    entrada["otras_series"] = [
        x for x in entrada.get("otras_series") or []
        if x.get("fuente") != "correccion_manual"
        and (x["tipo"], x["numero"], x["serie"]) not in claves
    ] + manuales


def ensamblar_entrada(raw: dict, parsed: dict) -> dict:
    """Combina los datos del listado HTML con el parsing del PDF."""
    # La fecha, en orden de preferencia: la del PDF (resolución o encabezado),
    # la de la columna «Fecha» del listado y, sólo si no hay ninguna, el
    # placeholder YYYY-01-01. `fecha_fuente` dice cuál ganó, para auditar y
    # para que `reparse.py` siga reintentando el PDF en las que no son "pdf".
    # La del listado coincide con la del PDF en 235 de 245 casos (ver
    # `fetch._fecha_de_la_fila`); el placeholder amontonaba la actividad
    # reciente al 1 de enero, que es el modo de falla 1 de CLAUDE.md.
    fecha_pdf = (parsed.get("resolucion") or {}).get("fecha") or parsed.get("fecha_documento")
    fecha_listado = raw.get("fecha_listado")
    if fecha_pdf:
        fecha, fecha_fuente = fecha_pdf, "pdf"
    elif fecha_listado:
        fecha, fecha_fuente = fecha_listado, "listado"
    else:
        fecha, fecha_fuente = raw.get("fecha"), "placeholder"

    entrada = {
        "clave": raw.get("_key", ""),
        "fecha": fecha,
        "fecha_fuente": fecha_fuente,
        # Sólo la resolución que el PDF declara de verdad. Antes, cuando no
        # había ninguna, se rellenaba con el número sacado del nombre del
        # archivo —que es el número del propio documento, no de una
        # resolución— y quedaba una "Resolución Exenta N°2.370" que no existe.
        # Eran 600 de 607 entradas, y el dashboard las mostraba bajo el
        # encabezado "N° Resolución".
        #
        # La identidad del documento vive en `documento`; la fecha no depende
        # de este campo (usa `parsed["resolucion"]`, no el relleno).
        "resolucion": parsed.get("resolucion"),
        "sesion": parsed.get("sesion"),
        "ncg": parsed.get("ncg"),
        "documento": parsed.get("documento"),
        "tipo_acuerdo": inferir_tipo_acuerdo(raw.get("descripcion", ""),
                                             (parsed or {}).get("tema")),
        "descripcion_cmf": raw.get("descripcion", ""),
        "url_documento": raw.get("url_documento"),
        "parsed": parsed.get("parsed", False),
    }

    # Estos campos se guardan SIEMPRE, no sólo cuando parsed=True.
    #
    # `parsed` es False cuando el PDF no dio ni un `ncg` ni un `modifica[]`, que
    # es el caso de casi toda circular u oficio circular. Pero ese documento
    # igual pudo aportar vigencia, capítulos RAN, referencias MSI o el bloque
    # REF. Condicionar el guardado al flag tiraba todo eso a la basura: el
    # dashboard construye la Agenda de tareas a partir de `vigencia` y las
    # tarjetas a partir de `tema`/`resumen_acciones`, así que las pestañas
    # quedaban vacías para el 83% de las entradas.
    modifica = parsed.get("modifica") or []
    # Fallback: extraer norma afectada desde descripcion_cmf cuando el PDF no la detecta
    if not modifica:
        modifica = _modifica_desde_descripcion(raw.get("descripcion", ""))

    entrada["modifica"] = modifica
    entrada["vigencia"] = parsed.get("vigencia") or {}
    entrada["ran_referencias"] = parsed.get("ran_referencias") or []
    entrada["msi_referencias"] = parsed.get("msi_referencias") or []
    entrada["archivos_afectados"] = parsed.get("archivos_afectados") or []
    # Hitos de cumplimiento con fecha que no son la vigencia (ver
    # `parser._parse_obligaciones`). Campo aditivo: ausente = vacío.
    entrada["obligaciones"] = parsed.get("obligaciones") or []
    entrada["tema"] = parsed.get("tema") or ""
    entrada["resumen_acciones"] = parsed.get("resumen_acciones") or []
    # Normas de otra serie (ex-SBIF, UAF) que el documento modifica o deroga.
    # Aparte de `modifica[]` porque no son normas CMF: ver
    # `parser._normas_de_otra_serie`.
    entrada["otras_series"] = parsed.get("otras_series") or []
    # Lo que el listado de la CMF dice que el documento modifica y deroga. Va
    # en un campo propio y no dentro de `modifica[]`, que es lo que dice el PDF:
    # mezclar fuentes en esa lista ya obligó al dashboard a ignorar las entradas
    # con `fuente: "descripcion_cmf"`. Sólo se emite si el `raw` lo trae, para
    # que un ensamblado sin listado —`reparse.py`— no lo borre.
    if "relaciones_cmf" in raw:
        entrada["relaciones_cmf"] = raw["relaciones_cmf"]
    # La fecha de la fila, con la misma regla: `reparse.py` la arrastra de la
    # entrada guardada para que un PDF que sigue ilegible no vuelva al
    # placeholder.
    if raw.get("fecha_listado"):
        entrada["fecha_listado"] = raw["fecha_listado"]

    completar_documento(entrada)
    aplicar_correcciones(entrada, verificar=True)
    _avisar_incoherencias(entrada)
    return entrada


def _avisar_incoherencias(entrada: dict) -> None:
    """Warning cuando la clave y la fecha no cuentan la misma historia.

    Basta con la clave: su año sale de la URL o, si la URL no lo trae, de las
    columnas del listado (`fetch._fecha_y_numero_desde_columnas`), así que
    comparar también contra la URL no agrega nada. No bloquea: la entrada se
    guarda igual. Existe porque los dos defectos que
    motivaron esto no se veían en ningún lado. Una clave `0000_` significa que
    no se supo el año del documento, y ahí empiezan las colisiones del diff. Y
    una fecha con otro año que la clave es casi siempre una fecha *citada* que
    el parser tomó por la del encabezado: la NCG 520/2024 figuró fechada el
    6 de noviembre de 1995, que es la fecha de la NCG 64 que deroga.
    """
    clave = entrada.get("clave") or ""
    fecha = entrada.get("fecha") or ""
    if clave.startswith("0000_"):
        logger.warning("Clave sin año: %s (%s)", clave, entrada.get("url_documento"))
    elif fecha and fecha[:4] != clave[:4]:
        logger.warning(
            "La fecha %s no calza con el año de la clave %s (%s)",
            fecha, clave, entrada.get("url_documento"),
        )


def _ultima_posicion(patron: re.Pattern, texto: str) -> int | None:
    """Dónde empieza la última coincidencia de `patron` en `texto`, o None."""
    return max((m.start() for m in patron.finditer(texto)), default=None)


def _modifica_desde_descripcion(descripcion: str) -> list[dict]:
    """Extrae normas afectadas desde la descripcion_cmf cuando el PDF no las detectó."""
    desc_upper = descripcion.upper()
    if "MODIFICA" not in desc_upper and "DEROGA" not in desc_upper:
        return []
    resultado = []
    for m in _menciones_en_descripcion(descripcion):
        # La acción se decide por norma y no para toda la descripción. Antes
        # era `"Derógase" if "DEROGA" in desc_upper else "Modifícase"`, o sea
        # en bloque: "MODIFICA NORMA DE CARÁCTER GENERAL N°152 … DEROGA OFICIO
        # CIRCULAR N°502" dejaba también la 152 como derogada. Manda el verbo
        # que gobierna a *esa* mención, que es el más cercano por la izquierda.
        # El más cercano, no el primero de la ventana: con `.search` quedaba el
        # primero, y en «MODIFICA NCG N°10, DEROGA NCG N°20 Y MODIFICA NCG N°30»
        # la 30 salía derogada (lo detectó la revisión con Gemini, 16-09-2026).
        previo = desc_upper[max(0, m.start() - 60):m.start()]
        deroga = _ultima_posicion(_DEROGA_VERBO, previo)
        modifica = _ultima_posicion(_MODIFICA_VERBO, previo)
        if deroga is not None and (modifica is None or deroga > modifica):
            accion = "Derógase"
        else:
            accion = "Modifícase"
        tipo = _tipo_cuerpo(m.group(1))
        numero = int(m.group(2).replace(".", ""))
        resultado.append({
            "norma": etiqueta_norma(tipo, numero),
            "numero_norma": numero,
            "tipo_norma": tipo,
            "seccion_romana": None,
            "acciones": [accion],
            "vigencia": {},
            "fuente": "descripcion_cmf",
        })
    return resultado


def guardar_diferencial(nuevas: list[dict], fecha: str | None = None) -> Path:
    """Escribe el JSON diferencial del día en data/daily/YYYY-MM-DD.json.

    Idempotente: si el archivo ya existe (workflow corrió dos veces el mismo
    día, bootstrap + run), mergea las entradas previas con las nuevas usando
    `clave` como llave de deduplicación. Las nuevas pisan a las previas para
    que un re-procesamiento corregido prevalezca.
    """
    DAILY_DIR.mkdir(parents=True, exist_ok=True)

    hoy = fecha or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = DAILY_DIR / f"{hoy}.json"

    previas: list[dict] = []
    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                previas = json.load(f).get("new_entries", []) or []
        except (json.JSONDecodeError, OSError) as e:
            # No perder datos: respaldar el archivo corrupto antes de
            # sobrescribirlo. El sufijo deja de terminar en .json para que
            # dashboard.py (glob "*.json") no intente parsear el respaldo.
            backup = path.with_name(
                f"{path.name}.corrupt-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
            )
            try:
                path.rename(backup)
                logger.warning(
                    "No se pudo leer %s para merge (%s); respaldado en %s",
                    path, e, backup.name,
                )
            except OSError as e2:
                logger.error("No se pudo respaldar %s corrupto: %s", path, e2)

    por_clave: dict[str, dict] = {e.get("clave", ""): e for e in previas if e.get("clave")}
    for e in nuevas:
        por_clave[e.get("clave", "")] = e
    fusionadas = [e for k, e in por_clave.items() if k]

    payload = {
        "date": hoy,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "new_entries": fusionadas,
    }

    # newline: ver el comentario de `OUTPUT.write_text` en dashboard.py.
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    logger.info(
        "Diferencial guardado: %s (%d nuevas, %d previas, %d total)",
        path, len(nuevas), len(previas), len(fusionadas),
    )
    return path
