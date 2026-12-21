"""Consultas que alimentan las salidas del bloque C. Cada una devuelve un DataFrame.

Versión provisional de los métodos que expondrá el bloque A (estadisticas.*).
Llevan los mismos nombres que el contrato del reparto para que, cuando A entregue
los suyos, baste con cambiar el import.

Todas reciben una conexión abierta (salidas.config.conectar) y las fechas en ISO
'AAAA-MM-DD'. Los valores van siempre con "?", nunca pegados al texto del SQL.
"""
from datetime import date, timedelta

import pandas as pd

# Demanda pico por categoría.
# La demanda pico es el máximo de unidades pedidas A LA VEZ, no la suma de la semana:
# la misma cámara se usa el lunes y el martes, así que sumar no sirve para compararlo
# con el stock.
# El máximo de sesiones a la vez siempre se da en el instante en que empieza alguna
# sesión, así que basta con mirar esos instantes:
#   1. instantes: cada (fecha, hora de inicio) de una sesión no cancelada del rango.
#   2. demanda_instante: en cada instante, las sesiones que están en marcha
#      (empezaron antes o justo entonces y aún no han acabado) y lo que piden por categoría.
#   3. pico: el máximo de esos valores por categoría.
#   4. disp: unidades disponibles por categoría (stock menos las que están en reparación).
#
# Filtro de consumibles: "(? = 0 OR m.es_consumible = 0)". Si se pasa 0 (no excluir),
# la primera parte es verdadera y entran todos; si se pasa 1, solo los no consumibles.
# Va en dos sitios (demanda y disponibles), así que el valor se pasa dos veces.
# El final usa JOIN disp (no LEFT JOIN): una categoría que se queda sin materiales
# tras el filtro (Consumibles) no sale, en vez de salir con 0 / 0.
SQL_DEMANDA_POR_CATEGORIA = """
WITH instantes AS (
    SELECT DISTINCT fecha_sesion, hora_inicio_sesion AS hora
    FROM sesion
    WHERE estado <> 'cancelada'
      AND fecha_sesion BETWEEN ? AND ?
),
demanda_instante AS (
    SELECT i.fecha_sesion, i.hora, m.id_categoria, SUM(sm.cantidad) AS unidades
    FROM instantes i
    JOIN sesion s
      ON s.fecha_sesion = i.fecha_sesion
     AND s.hora_inicio_sesion <= i.hora
     AND i.hora < s.hora_fin_sesion
     AND s.estado <> 'cancelada'
    JOIN sesion_material sm ON sm.id_sesion = s.id_sesion
    JOIN material m         ON m.id_material = sm.id_material
    WHERE (? = 0 OR m.es_consumible = 0)
    GROUP BY i.fecha_sesion, i.hora, m.id_categoria
),
pico AS (
    SELECT id_categoria, MAX(unidades) AS demanda
    FROM demanda_instante
    GROUP BY id_categoria
),
disp AS (
    SELECT m.id_categoria, SUM(m.stock_total - m.en_reparacion) AS disponibles
    FROM material m
    WHERE (? = 0 OR m.es_consumible = 0)
    GROUP BY m.id_categoria
)
SELECT c.nombre_categoria    AS categoria,
       COALESCE(p.demanda, 0) AS demanda,
       d.disponibles          AS disponibles
FROM categoria c
JOIN disp d      ON d.id_categoria = c.id_categoria
LEFT JOIN pico p ON p.id_categoria = c.id_categoria
ORDER BY c.id_categoria  -- por nombre, SQLite pondría 'Ópticas' tras 'Soportes' (Ó > z)
"""


def demanda_por_categoria(con, fecha_ini, fecha_fin, excluir_consumibles=True):
    """Demanda pico frente a unidades disponibles, por categoría, entre dos fechas (incluidas).

    excluir_consumibles: si es True (por defecto), no cuenta el material consumible.
        Se gasta y no vuelve, así que compararlo con el stock no tiene sentido, y además
        su stock (tarjetas, pilas...) es tan alto que aplasta la escala del gráfico.
    Devuelve un DataFrame con las columnas: categoria, demanda, disponibles.
    Las categorías sin sesiones en el rango salen con demanda 0; las que no tienen
    ningún material (tras el filtro) no salen.
    """
    excluir = int(bool(excluir_consumibles))
    return pd.read_sql_query(
        SQL_DEMANDA_POR_CATEGORIA,
        con,
        params=(str(fecha_ini), str(fecha_fin), excluir, excluir),
    )


# Demanda pico por material: el mismo cálculo, agrupado por material en vez de por categoría.
# Hace falta porque la categoría suma materiales distintos y esconde las faltas
# (12-01-2027: faltan DSLR, pero "Cámaras" suma DSLR + vídeo y parece que sobra).
# No se puede sacar la categoría sumando los picos de sus materiales: cada material
# puede tener su pico en un momento distinto. Por eso son dos consultas.
#
# Filtro opcional por categoría: "? IS NULL OR nombre = ?". Si categoria es None,
# la primera parte es verdadera y salen todas; si no, filtra. Por eso va dos veces.
# falta = MAX(demanda - disponibles, 0): con dos argumentos, MAX de SQLite devuelve el mayor.
SQL_DEMANDA_POR_MATERIAL = """
WITH instantes AS (
    SELECT DISTINCT fecha_sesion, hora_inicio_sesion AS hora
    FROM sesion
    WHERE estado <> 'cancelada'
      AND fecha_sesion BETWEEN ? AND ?
),
demanda_instante AS (
    SELECT i.fecha_sesion, i.hora, sm.id_material, SUM(sm.cantidad) AS unidades
    FROM instantes i
    JOIN sesion s
      ON s.fecha_sesion = i.fecha_sesion
     AND s.hora_inicio_sesion <= i.hora
     AND i.hora < s.hora_fin_sesion
     AND s.estado <> 'cancelada'
    JOIN sesion_material sm ON sm.id_sesion = s.id_sesion
    GROUP BY i.fecha_sesion, i.hora, sm.id_material
),
pico AS (
    SELECT id_material, MAX(unidades) AS demanda
    FROM demanda_instante
    GROUP BY id_material
)
SELECT c.nombre_categoria                     AS categoria,
       m.nombre_material                      AS material,
       COALESCE(p.demanda, 0)                 AS demanda,
       m.stock_total - m.en_reparacion        AS disponibles,
       MAX(COALESCE(p.demanda, 0) - (m.stock_total - m.en_reparacion), 0) AS falta
FROM material m
JOIN categoria c ON c.id_categoria = m.id_categoria
LEFT JOIN pico p ON p.id_material  = m.id_material
WHERE (? IS NULL OR c.nombre_categoria = ?)
ORDER BY m.id_categoria, m.id_material
"""


def demanda_por_material(con, fecha_ini, fecha_fin, categoria=None):
    """Demanda pico frente a unidades disponibles, por material, entre dos fechas (incluidas).

    categoria: nombre de una categoría para ver solo sus materiales, o None para todos.
    Devuelve un DataFrame con: categoria, material, demanda, disponibles, falta.
    Si la categoría no existe, el DataFrame sale vacío.
    """
    return pd.read_sql_query(
        SQL_DEMANDA_POR_MATERIAL,
        con,
        params=(str(fecha_ini), str(fecha_fin), categoria, categoria),
    )


# Sesiones por día de la semana (para el countplot).
# Devuelve UNA FILA POR SESIÓN, no los totales: countplot cuenta las filas él mismo.
# strftime('%w') da el día de la semana como texto: '0' = domingo ... '6' = sábado.
# Solo funciona con fechas ISO AAAA-MM-DD (lo garantiza el CHECK del esquema).
SQL_SESIONES_POR_DIA = """
SELECT id_sesion,
       fecha_sesion,
       CAST(strftime('%w', fecha_sesion) AS INTEGER) AS num_dia,
       estado
FROM sesion
WHERE estado <> 'cancelada'
  AND fecha_sesion BETWEEN ? AND ?
ORDER BY fecha_sesion, hora_inicio_sesion
"""

# Número de strftime('%w') -> nombre del día.
NOMBRES_DIA = {1: "Lunes", 2: "Martes", 3: "Miércoles", 4: "Jueves",
               5: "Viernes", 6: "Sábado", 0: "Domingo"}
# Orden de la semana española (empieza en lunes), no el alfabético.
ORDEN_DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def sesiones_por_dia(con, fecha_ini, fecha_fin):
    """Una fila por sesión no cancelada entre dos fechas (incluidas), con su día de la semana.

    Devuelve un DataFrame con: id_sesion, fecha_sesion, num_dia, estado, dia.
    'dia' es categórica y ordenada de lunes a domingo, para que los gráficos
    respeten ese orden en vez del alfabético.
    """
    df = pd.read_sql_query(
        SQL_SESIONES_POR_DIA, con, params=(str(fecha_ini), str(fecha_fin))
    )
    df["dia"] = pd.Categorical(
        df["num_dia"].map(NOMBRES_DIA), categories=ORDEN_DIAS, ordered=True
    )
    return df


# Material más usado (para el barplot horizontal).
# Aquí SÍ se suman las unidades de todo el rango: la pregunta es cuánto se usa cada
# material, no si alcanza el stock en un momento dado (eso es la demanda pico).
# sesiones = en cuántas sesiones aparece. COUNT(DISTINCT) por claridad: con la clave
# primaria (id_sesion, id_material) un material no puede salir dos veces en una sesión.
# Empates: más sesiones primero y luego por id, para que el orden sea siempre el mismo.
# LIMIT ? admite parámetro; en SQLite, LIMIT -1 significa "sin límite".
SQL_MATERIAL_MAS_USADO = """
SELECT m.nombre_material           AS material,
       c.nombre_categoria          AS categoria,
       SUM(sm.cantidad)            AS unidades,
       COUNT(DISTINCT s.id_sesion) AS sesiones
FROM sesion s
JOIN sesion_material sm ON sm.id_sesion   = s.id_sesion
JOIN material m         ON m.id_material  = sm.id_material
JOIN categoria c        ON c.id_categoria = m.id_categoria
WHERE s.estado <> 'cancelada'
  AND s.fecha_sesion BETWEEN ? AND ?
GROUP BY m.id_material
ORDER BY unidades DESC, sesiones DESC, m.id_material
LIMIT ?
"""


def material_mas_usado(con, fecha_ini, fecha_fin, top=10):
    """Materiales ordenados por unidades pedidas entre dos fechas (incluidas), de más a menos.

    top: cuántos devolver (None = todos).
    Devuelve un DataFrame con: material, categoria, unidades, sesiones.
    Solo salen los materiales pedidos al menos una vez en el rango.
    """
    limite = -1 if top is None else int(top)
    return pd.read_sql_query(
        SQL_MATERIAL_MAS_USADO, con, params=(str(fecha_ini), str(fecha_fin), limite)
    )


# Unidades pedidas por sesión y categoría (para boxplot / violinplot / stripplot).
# Una fila por cada pareja (sesión, categoría): cada punto del gráfico es una sesión
# y la caja muestra cómo varía lo que se pide de esa categoría.
# Si una sesión no pide nada de una categoría, no sale fila (no se mete un 0): el
# gráfico responde a "cuando se pide esta categoría, ¿cuántas unidades se piden?".
# Se ordena por id_categoria porque seaborn coloca las categorías del eje en el
# orden en que aparecen en los datos.
SQL_UNIDADES_POR_SESION = """
SELECT s.id_sesion,
       s.fecha_sesion,
       c.nombre_categoria AS categoria,
       SUM(sm.cantidad)   AS unidades
FROM sesion s
JOIN sesion_material sm ON sm.id_sesion   = s.id_sesion
JOIN material m         ON m.id_material  = sm.id_material
JOIN categoria c        ON c.id_categoria = m.id_categoria
WHERE s.estado <> 'cancelada'
  AND s.fecha_sesion BETWEEN ? AND ?
GROUP BY s.id_sesion, c.id_categoria
ORDER BY c.id_categoria, s.fecha_sesion, s.hora_inicio_sesion
"""


def unidades_por_sesion(con, fecha_ini, fecha_fin):
    """Unidades que pide cada sesión de cada categoría, entre dos fechas (incluidas).

    Devuelve un DataFrame con: id_sesion, fecha_sesion, categoria, unidades.
    Una fila por pareja (sesión, categoría); sin filas con 0.
    """
    return pd.read_sql_query(
        SQL_UNIDADES_POR_SESION, con, params=(str(fecha_ini), str(fecha_fin))
    )


# Sesiones de una semana (equivale a sesion_repo.semana del contrato).
# Una fila por sesión con todo lo que sale en la hoja de la reunión y en la ficha:
# fecha, horario, espacio, profesor, grupo, turno, equipos, titulación, módulo,
# práctica y estado.
# Incluye las canceladas: el informe las muestra con su estado para que se vea que
# se cancelaron. Quien no las quiera, las filtra con df[df.estado != "cancelada"].
#
# El SELECT con sus JOIN se escribe una vez (_SELECT_SESION) y lo usan dos consultas:
# la de la semana y la de la ficha. Unir dos textos FIJOS del programa no es inyección:
# los valores del usuario siguen yendo con "?".
_SELECT_SESION = """
SELECT s.id_sesion,
       s.fecha_sesion,
       s.hora_inicio_sesion,
       s.hora_fin_sesion,
       e.nombre_espacio       AS espacio,
       s.profesor,
       g.codigo_grupo         AS grupo,
       g.turno,
       s.num_equipos,
       -- Titulación del módulo; si la plantilla no tiene módulo, la del grupo.
       -- COALESCE devuelve el primer valor que no sea NULL.
       COALESCE(t.nombre_titulacion, tg.nombre_titulacion) AS titulacion,
       mo.nombre_modulo       AS modulo,
       p.codigo_plantilla_P   AS codigo,
       p.nombre_plantilla_P   AS practica,
       s.estado
FROM sesion s
JOIN espacio e             ON e.id_espacio     = s.id_espacio
JOIN plantilla_practica p  ON p.id_plantilla_P = s.id_plantilla_P
-- LEFT JOIN: una plantilla puede no tener módulo (solo el área, p. ej. "PRÁCTICAS
-- DE CÁMARA"). Con JOIN normal esa sesión desaparecería; así sale con módulo y
-- titulación a NULL.
LEFT JOIN modulo mo        ON mo.id_modulo     = p.id_modulo
LEFT JOIN titulacion t     ON t.id_titulacion  = mo.id_titulacion
-- id_grupo es NOT NULL en sesion: JOIN normal, toda sesión tiene grupo.
JOIN grupo g               ON g.id_grupo       = s.id_grupo
JOIN titulacion tg         ON tg.id_titulacion = g.id_titulacion
"""

SQL_SESIONES_SEMANA = _SELECT_SESION + """
WHERE s.fecha_sesion BETWEEN ? AND ?
ORDER BY s.fecha_sesion, s.hora_inicio_sesion, e.nombre_espacio, s.id_sesion
"""

SQL_FICHA_CABECERA = _SELECT_SESION + """
WHERE s.id_sesion = ?
"""

# Material de una sesión para la ficha, ordenado por categoría para poder agruparlo.
# La cantidad sale de sesion_material (lo que pide ESTA sesión). La nota está en
# plantilla_material: LEFT JOIN porque una sesión puede llevar material que no está
# en su plantilla, y entonces no tiene nota (NULL) pero tiene que salir igual.
SQL_FICHA_MATERIAL = """
SELECT c.nombre_categoria AS categoria,
       m.nombre_material  AS material,
       sm.cantidad,
       pm.nota
FROM sesion_material sm
JOIN sesion s    ON s.id_sesion    = sm.id_sesion
JOIN material m  ON m.id_material  = sm.id_material
JOIN categoria c ON c.id_categoria = m.id_categoria
LEFT JOIN plantilla_material pm
       ON pm.id_plantilla_P = s.id_plantilla_P
      AND pm.id_material    = sm.id_material
WHERE sm.id_sesion = ?
ORDER BY c.id_categoria, m.id_material
"""


def lunes_de(fecha):
    """Lunes de la semana de una fecha (date o texto ISO 'AAAA-MM-DD').

    weekday() da 0 el lunes ... 6 el domingo, así que restando esos días se llega al lunes.
    date.fromisoformat lanza ValueError si el texto no es una fecha ISO válida.
    """
    if isinstance(fecha, str):
        fecha = date.fromisoformat(fecha)
    return fecha - timedelta(days=fecha.weekday())


def sesiones_semana(con, fecha_lunes):
    """Sesiones de la semana (lunes a domingo) que contiene fecha_lunes.

    Si fecha_lunes no es lunes, se usa el lunes de su semana (así no falla si la
    interfaz pasa, por ejemplo, el día de hoy).
    Devuelve un DataFrame con: id_sesion, fecha_sesion, hora_inicio_sesion,
    hora_fin_sesion, espacio, profesor, grupo, turno, num_equipos, titulacion, modulo, codigo, practica, estado.
    """
    lunes = lunes_de(fecha_lunes)
    domingo = lunes + timedelta(days=6)  # hasta el domingo: no se pierde nada del finde
    return pd.read_sql_query(
        SQL_SESIONES_SEMANA, con, params=(lunes.isoformat(), domingo.isoformat())
    )


def ficha_sesion(con, id_sesion):
    """Datos para la ficha PDF de una sesión. Devuelve (cabecera, material).

    cabecera: diccionario con id_sesion, fecha_sesion, hora_inicio_sesion,
              hora_fin_sesion, espacio, profesor, grupo, turno, num_equipos,
              titulacion, modulo, codigo, practica y estado.
    material: DataFrame con categoria, material, cantidad y nota, ordenado por categoría.
    Lanza ValueError si la sesión no existe.
    """
    cabecera = pd.read_sql_query(SQL_FICHA_CABECERA, con, params=(int(id_sesion),))
    if cabecera.empty:
        raise ValueError(f"No existe la sesión {id_sesion}")
    material = pd.read_sql_query(SQL_FICHA_MATERIAL, con, params=(int(id_sesion),))
    # iloc[0]: la única fila; to_dict() la convierte en {columna: valor}.
    return cabecera.iloc[0].to_dict(), material


# Otras sesiones que ocupan el mismo espacio a la vez que una sesión dada (para el
# aviso de la ficha). Mismo criterio que SQL_CONFLICTOS_ESPACIO:
#   - solape estricto: o.inicio < s.fin AND s.inicio < o.fin;
#   - no cuentan las canceladas, ni la otra ni la propia (s.estado <> 'cancelada'):
#     una sesión cancelada no ocupa nada, no tiene sentido avisarla;
#   - en los puntos de recogida (comprueba_solape = 0) no hay aviso.
SQL_SOLAPES_ESPACIO = """
SELECT o.id_sesion,
       p.codigo_plantilla_P AS codigo,
       o.hora_inicio_sesion,
       o.hora_fin_sesion
FROM sesion s
JOIN espacio e ON e.id_espacio = s.id_espacio
JOIN sesion o
  ON o.fecha_sesion = s.fecha_sesion
 AND o.id_espacio   = s.id_espacio
 AND o.id_sesion   <> s.id_sesion
 AND o.hora_inicio_sesion < s.hora_fin_sesion
 AND s.hora_inicio_sesion < o.hora_fin_sesion
JOIN plantilla_practica p ON p.id_plantilla_P = o.id_plantilla_P
WHERE s.id_sesion = ?
  AND s.estado <> 'cancelada'
  AND o.estado <> 'cancelada'
  AND e.comprueba_solape = 1
ORDER BY o.hora_inicio_sesion, o.id_sesion
"""


def solapes_espacio(con, id_sesion):
    """Sesiones que coinciden en espacio y hora con id_sesion.

    DataFrame con id_sesion, codigo, hora_inicio_sesion y hora_fin_sesion
    (vacío si no hay solape).
    """
    return pd.read_sql_query(SQL_SOLAPES_ESPACIO, con, params=(int(id_sesion),))


# Conflictos (equivale a disponibilidad.conflictos del contrato). Dos consultas:
#
# 1) MATERIAL: para cada sesión y cada material que pide, el pico de demanda
#    DURANTE esa sesión (no en todo el día) frente a lo disponible.
#    activas:      sesiones no canceladas del rango.
#    instantes:    horas de inicio de las sesiones activas (ahí cae siempre el máximo).
#    demanda:      en cada instante, unidades de cada material que piden las sesiones en marcha.
#    pico_sesion:  para la sesión a, el máximo de la demanda en los instantes que caen
#                  dentro de su horario (a.inicio <= instante < a.fin).
#                  También guarda propias: lo que pide la sesión a ella sola.
#    Sale si:
#      - falta:     pedidas > disponibles (aunque la sesión esté sola: pide más de lo que hay).
#      - al límite: pedidas = disponibles Y pedidas > propias, es decir, otra sesión
#                   comparte ese material en el pico. Una sesión sola que pide todo lo
#                   que hay (1 consola de 1) no es un conflicto: no avisa.
#    con_sesiones: las otras sesiones que se solapan con a y piden ese material
#                  (GROUP_CONCAT las une en un texto "3, 5").
#
# 2) ESPACIO: para cada sesión, las otras sesiones no canceladas del mismo día que
#    se solapan con ella en el mismo espacio.
#
# Solape (en las dos): b.inicio < a.fin AND a.inicio < b.fin. Con "<" estricto, dos
# sesiones contiguas (una acaba 11:10, la otra empieza 11:10) no chocan.
SQL_CONFLICTOS_MATERIAL = """
WITH activas AS (
    SELECT *
    FROM sesion
    WHERE estado <> 'cancelada'
      AND fecha_sesion BETWEEN ? AND ?
),
instantes AS (
    SELECT DISTINCT fecha_sesion, hora_inicio_sesion AS hora
    FROM activas
),
demanda AS (
    SELECT i.fecha_sesion, i.hora, sm.id_material, SUM(sm.cantidad) AS unidades
    FROM instantes i
    JOIN activas c
      ON c.fecha_sesion = i.fecha_sesion
     AND c.hora_inicio_sesion <= i.hora
     AND i.hora < c.hora_fin_sesion
    JOIN sesion_material sm ON sm.id_sesion = c.id_sesion
    GROUP BY i.fecha_sesion, i.hora, sm.id_material
),
pico_sesion AS (
    SELECT a.id_sesion, sm.id_material, sm.cantidad AS propias, MAX(d.unidades) AS pedidas
    FROM activas a
    JOIN sesion_material sm ON sm.id_sesion = a.id_sesion
    JOIN demanda d
      ON d.fecha_sesion = a.fecha_sesion
     AND d.id_material  = sm.id_material
     AND a.hora_inicio_sesion <= d.hora
     AND d.hora < a.hora_fin_sesion
    GROUP BY a.id_sesion, sm.id_material, sm.cantidad
)
SELECT 'material'                       AS tipo,
       CASE WHEN ps.pedidas > m.stock_total - m.en_reparacion
            THEN 'falta' ELSE 'al límite' END AS gravedad,
       a.fecha_sesion,
       a.id_sesion,
       a.hora_inicio_sesion,
       a.hora_fin_sesion,
       m.nombre_material                AS recurso,
       ps.pedidas,
       m.stock_total - m.en_reparacion  AS disponibles,
       MAX(ps.pedidas - (m.stock_total - m.en_reparacion), 0) AS falta,
       (SELECT GROUP_CONCAT(o.id_sesion, ', ')
        FROM activas o
        JOIN sesion_material so
          ON so.id_sesion = o.id_sesion AND so.id_material = ps.id_material
        WHERE o.fecha_sesion = a.fecha_sesion
          AND o.id_sesion <> a.id_sesion
          AND o.hora_inicio_sesion < a.hora_fin_sesion
          AND a.hora_inicio_sesion < o.hora_fin_sesion) AS con_sesiones
FROM pico_sesion ps
JOIN activas a  ON a.id_sesion   = ps.id_sesion
JOIN material m ON m.id_material = ps.id_material
WHERE ps.pedidas > m.stock_total - m.en_reparacion
   OR (ps.pedidas = m.stock_total - m.en_reparacion AND ps.pedidas > ps.propias)
"""

SQL_CONFLICTOS_ESPACIO = """
WITH activas AS (
    SELECT *
    FROM sesion
    WHERE estado <> 'cancelada'
      AND fecha_sesion BETWEEN ? AND ?
)
SELECT 'espacio'            AS tipo,
       'ocupado'            AS gravedad,
       a.fecha_sesion,
       a.id_sesion,
       a.hora_inicio_sesion,
       a.hora_fin_sesion,
       e.nombre_espacio     AS recurso,
       GROUP_CONCAT(b.id_sesion, ', ') AS con_sesiones
FROM activas a
JOIN activas b
  ON b.fecha_sesion = a.fecha_sesion
 AND b.id_espacio   = a.id_espacio
 AND b.id_sesion   <> a.id_sesion
 AND b.hora_inicio_sesion < a.hora_fin_sesion
 AND a.hora_inicio_sesion < b.hora_fin_sesion
JOIN espacio e ON e.id_espacio = a.id_espacio
-- Los puntos de recogida (DTO técnico, furgo...) tienen comprueba_solape = 0: ahí
-- pueden coincidir varias prácticas sin que sea un conflicto. El material de esas
-- sesiones sí se sigue comprobando (eso es SQL_CONFLICTOS_MATERIAL).
WHERE e.comprueba_solape = 1
GROUP BY a.id_sesion
"""

COLUMNAS_CONFLICTOS = [
    "tipo", "gravedad", "fecha_sesion", "id_sesion", "hora_inicio_sesion",
    "hora_fin_sesion", "recurso", "pedidas", "disponibles", "falta", "con_sesiones",
]


def conflictos(con, fecha_ini, fecha_fin):
    """Conflictos de material y de espacio entre dos fechas (incluidas), sin canceladas.

    Una fila por sesión y recurso en conflicto. Columnas:
      tipo         'material' o 'espacio'
      gravedad     'falta', 'al límite' (material) u 'ocupado' (espacio).
                   'al límite' solo si otra sesión comparte ese material a la vez.
      fecha_sesion, id_sesion, hora_inicio_sesion, hora_fin_sesion
      recurso      nombre del material o del espacio
      pedidas, disponibles, falta   solo en material (vacías en espacio)
      con_sesiones las otras sesiones implicadas, como texto "3, 5"
    """
    params = (str(fecha_ini), str(fecha_fin))
    material = pd.read_sql_query(SQL_CONFLICTOS_MATERIAL, con, params=params)
    espacio = pd.read_sql_query(SQL_CONFLICTOS_ESPACIO, con, params=params)

    # Se unen las dos tablas. Las columnas que espacio no tiene quedan vacías (NaN).
    # Se descartan las tablas vacías antes de concat: si no, pandas avisa de que en el
    # futuro cambiará cómo trata los DataFrames vacíos.
    partes = [df for df in (material, espacio) if not df.empty]
    if not partes:
        return pd.DataFrame(columns=COLUMNAS_CONFLICTOS)
    df = pd.concat(partes, ignore_index=True).reindex(columns=COLUMNAS_CONFLICTOS)

    # Int64 (con mayúscula) es el entero de pandas que admite huecos: sin esto, las
    # columnas con huecos pasarían a decimales (6.0 en vez de 6).
    for columna in ("pedidas", "disponibles", "falta"):
        df[columna] = df[columna].astype("Int64")

    return df.sort_values(
        ["fecha_sesion", "hora_inicio_sesion", "id_sesion", "tipo", "recurso"],
        ignore_index=True,
    )


# ---------------------------------------------------------------------------------------
# Importación de inventario.
# PROVISIONAL: escribir en material es tarea de MaterialRepo (bloque A). Cuando exista,
# guardar_inventario se sustituye por sus métodos crear() / actualizar().
# ---------------------------------------------------------------------------------------

def nombres_categorias(con):
    """Lista con los nombres de las categorías de la base (para validar el Excel)."""
    filas = con.execute(
        "SELECT nombre_categoria FROM categoria ORDER BY id_categoria"
    ).fetchall()
    return [nombre for (nombre,) in filas]


def guardar_inventario(con, validas):
    """Guarda las filas válidas de ImportadorExcel.leer_inventario() en la tabla material.

    - Si el material ya existe (mismo nombre, sin distinguir mayúsculas), se actualizan
      su stock, unidades en reparación, consumible y categoría. El nombre no se toca.
    - Si no existe, se crea.
    Todo en UNA transacción: si falla una sola fila, no se guarda ninguna.
    Devuelve {"creados": n, "actualizados": n}.
    """
    # Nombre de categoría -> id, una sola consulta en vez de una por fila.
    id_categoria = dict(con.execute("SELECT nombre_categoria, id_categoria FROM categoria"))

    creados = actualizados = 0
    # "with con": si el bloque termina bien hace COMMIT; si salta una excepción hace
    # ROLLBACK y la vuelve a lanzar. sqlite3 abre la transacción solo antes del primer
    # INSERT/UPDATE. (Para el cierre de curso no vale: ahí hay CREATE TABLE.)
    with con:
        for fila in validas.itertuples(index=False):
            # COLLATE NOCASE: "trípode de vídeo" encuentra "Trípode de vídeo".
            # Ojo: solo ignora mayúsculas en letras sin tilde (A-Z), no en Á/á.
            existente = con.execute(
                "SELECT id_material FROM material WHERE nombre_material = ? COLLATE NOCASE",
                (fila.nombre_material,),
            ).fetchone()
            datos = (int(fila.stock_total), int(fila.en_reparacion), int(fila.es_consumible),
                     id_categoria[fila.categoria])
            if existente:
                con.execute(
                    "UPDATE material SET stock_total = ?, en_reparacion = ?, "
                    "es_consumible = ?, id_categoria = ? WHERE id_material = ?",
                    datos + (existente[0],),
                )
                actualizados += 1
            else:
                con.execute(
                    "INSERT INTO material (stock_total, en_reparacion, es_consumible, "
                    "id_categoria, nombre_material) VALUES (?, ?, ?, ?, ?)",
                    datos + (fila.nombre_material,),
                )
                creados += 1
    return {"creados": creados, "actualizados": actualizados}


if __name__ == "__main__":
    # Prueba rápida con la base configurada. Ejecutar desde la raíz del proyecto:
    #   python -m salidas.consultas
    from contextlib import closing

    from salidas.config import conectar

    with closing(conectar()) as con:
        print("Demanda pico por categoría, semanas del 11 al 22 de enero de 2027:")
        print(demanda_por_categoria(con, "2027-01-11", "2027-01-22").to_string(index=False))
        print("\nDemanda pico de la categoría Cámaras el 12-01-2027:")
        print(demanda_por_material(con, "2027-01-12", "2027-01-12", "Cámaras").to_string(index=False))
        print("\nSesiones por día de la semana, del 11 al 22 de enero de 2027:")
        print(sesiones_por_dia(con, "2027-01-11", "2027-01-22")["dia"].value_counts(sort=False).to_string())
        print("\nLos 5 materiales más usados, del 11 al 22 de enero de 2027:")
        print(material_mas_usado(con, "2027-01-11", "2027-01-22", top=5).to_string(index=False))
        print("\nUnidades por sesión: resumen por categoría, del 11 al 22 de enero de 2027:")
        ups = unidades_por_sesion(con, "2027-01-11", "2027-01-22")
        print(ups.groupby("categoria", sort=False)["unidades"].describe()[["count", "min", "50%", "max"]].to_string())
