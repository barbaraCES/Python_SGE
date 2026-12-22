"""
Bloque A · Estadísticas para los gráficos del bloque C.

Todas las consultas reciben un rango de fechas 'AAAA-MM-DD' (incluidas) y no
cuentan las sesiones canceladas ni el material consumible.

    from bd.estadisticas import Estadisticas
    est = Estadisticas(conexion)
    est.material_mas_usado("2026-12-01", "2026-12-31")
"""

DIAS = ("Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado")


class Estadisticas:

    def __init__(self, conexion):
        self.conexion = conexion

    @property
    def con(self):
        return self.conexion.con

    def demanda_por_categoria(self, fecha_ini, fecha_fin):
        """
        Por categoría: unidades pedidas en el rango (suma de todas las sesiones)
        y unidades disponibles en el inventario (stock - en reparación).

        Devuelve [{"etiqueta", "demanda", "stock"}], ordenado por categoría.
        """
        sql = """
            SELECT c.nombre_categoria AS etiqueta,
                   COALESCE(d.demanda, 0) AS demanda,
                   (SELECT COALESCE(SUM(m2.stock_total - m2.en_reparacion), 0)
                      FROM material m2
                     WHERE m2.id_categoria = c.id_categoria AND m2.es_consumible = 0) AS stock
            FROM categoria c
            LEFT JOIN (
                SELECT m.id_categoria, SUM(sm.cantidad) AS demanda
                FROM sesion_material sm
                JOIN sesion s   ON s.id_sesion = sm.id_sesion
                JOIN material m ON m.id_material = sm.id_material
                WHERE s.fecha_sesion BETWEEN ? AND ?
                  AND s.estado != 'cancelada' AND m.es_consumible = 0
                GROUP BY m.id_categoria
            ) d ON d.id_categoria = c.id_categoria
            WHERE EXISTS (SELECT 1 FROM material m3
                          WHERE m3.id_categoria = c.id_categoria AND m3.es_consumible = 0)
            ORDER BY c.nombre_categoria
        """
        return [dict(f) for f in self.con.execute(sql, (str(fecha_ini), str(fecha_fin)))]

    def ocupacion_por_dia(self, fecha_ini, fecha_fin):
        """
        Número de sesiones por día de la semana, de lunes a viernes.
        Devuelve [(día, número de sesiones)].
        """
        sql = """
            SELECT CAST(strftime('%w', fecha_sesion) AS INTEGER) AS dia, COUNT(*) AS total
            FROM sesion
            WHERE fecha_sesion BETWEEN ? AND ? AND estado != 'cancelada'
            GROUP BY dia
        """
        cuenta = {f["dia"]: f["total"] for f in self.con.execute(sql, (str(fecha_ini), str(fecha_fin)))}
        return [(DIAS[d], cuenta.get(d, 0)) for d in (1, 2, 3, 4, 5)]

    def material_mas_usado(self, fecha_ini, fecha_fin, limite=10):
        """
        Materiales con más unidades pedidas en el rango.
        Devuelve [(nombre del material, unidades)], de más a menos.
        """
        sql = """
            SELECT m.nombre_material, SUM(sm.cantidad) AS total
            FROM sesion_material sm
            JOIN sesion s   ON s.id_sesion = sm.id_sesion
            JOIN material m ON m.id_material = sm.id_material
            WHERE s.fecha_sesion BETWEEN ? AND ?
              AND s.estado != 'cancelada' AND m.es_consumible = 0
            GROUP BY m.id_material
            ORDER BY total DESC, m.nombre_material
            LIMIT ?
        """
        return [(f[0], f[1]) for f in self.con.execute(sql, (str(fecha_ini), str(fecha_fin), int(limite)))]
