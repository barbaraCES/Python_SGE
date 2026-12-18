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
# fecha, horario, espacio, profesor, titulación, módulo, práctica y estado.
# Incluye las canceladas: el informe las muestra con su estado para que se vea que
# se cancelaron. Quien no las quiera, las filtra con df[df.estado != "cancelada"].
SQL_SESIONES_SEMANA = """
SELECT s.id_sesion,
       s.fecha_sesion,
       s.hora_inicio_sesion,
       s.hora_fin_sesion,
       e.nombre_espacio       AS espacio,
       s.profesor,
       t.nombre_titulacion    AS titulacion,
       mo.nombre_modulo       AS modulo,
       p.codigo_plantilla_P   AS codigo,
       p.nombre_plantilla_P   AS practica,
       s.estado
FROM sesion s
JOIN espacio e             ON e.id_espacio     = s.id_espacio
JOIN plantilla_practica p  ON p.id_plantilla_P = s.id_plantilla_P
JOIN modulo mo             ON mo.id_modulo     = p.id_modulo
JOIN titulacion t          ON t.id_titulacion  = mo.id_titulacion
WHERE s.fecha_sesion BETWEEN ? AND ?
ORDER BY s.fecha_sesion, s.hora_inicio_sesion, e.nombre_espacio, s.id_sesion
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
    hora_fin_sesion, espacio, profesor, titulacion, modulo, codigo, practica, estado.
    """
    lunes = lunes_de(fecha_lunes)
    domingo = lunes + timedelta(days=6)  # hasta el domingo: no se pierde nada del finde
    return pd.read_sql_query(
        SQL_SESIONES_SEMANA, con, params=(lunes.isoformat(), domingo.isoformat())
    )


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
