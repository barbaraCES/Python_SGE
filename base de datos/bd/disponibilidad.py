"""
Bloque A · Disponibilidad: la pregunta central del programa.

¿Cuánto material queda libre en un día y una franja horaria?
¿Qué sesiones chocan por material o por espacio?

Dos sesiones se solapan si son el mismo día y
    A.inicio < B.fin  y  B.inicio < A.fin
Las sesiones canceladas no cuentan. El material consumible no se controla.
Los espacios con comprueba_solape = 0 (Dto. técnico, Exteriores) nunca se
marcan como ocupados.

Uso:
    from bd.disponibilidad import Disponibilidad
    disp = Disponibilidad(conexion)
    disp.libres("2026-12-10", "11:10", "14:15")
    disp.conflictos("2026-12-07", "2026-12-13")
    disp.semaforo(8)            # 'verde', 'ambar', 'rojo' o 'cancelada'
"""

from datetime import date, timedelta


class Disponibilidad:

    def __init__(self, conexion):
        self.conexion = conexion

    @property
    def con(self):
        return self.conexion.con

    # ------------------------------------------------------------------
    # Consultas de apoyo
    # ------------------------------------------------------------------

    def _sesiones_solapadas(self, fecha, inicio, fin, excluir_sesion=None):
        """Sesiones no canceladas de ese día que se solapan con la franja."""
        sql = """
            SELECT id_sesion, hora_inicio_sesion, hora_fin_sesion, id_espacio
            FROM sesion
            WHERE fecha_sesion = ?
              AND hora_inicio_sesion < ?      -- empieza antes de que acabe la franja
              AND ? < hora_fin_sesion         -- acaba después de que empiece la franja
              AND estado != 'cancelada'
              AND id_sesion != ?
        """
        return [dict(f) for f in self.con.execute(sql, (fecha, fin, inicio, excluir_sesion or -1))]

    def _material_de(self, ids_sesion):
        """{id_sesion: {id_material: cantidad}} para varias sesiones a la vez."""
        resultado = {i: {} for i in ids_sesion}
        if not ids_sesion:
            return resultado
        huecos = ", ".join("?" for _ in ids_sesion)
        sql = f"""
            SELECT sm.id_sesion, sm.id_material, sm.cantidad
            FROM sesion_material sm
            JOIN material m ON m.id_material = sm.id_material
            WHERE m.es_consumible = 0 AND sm.id_sesion IN ({huecos})
        """
        for f in self.con.execute(sql, ids_sesion):
            resultado[f["id_sesion"]][f["id_material"]] = f["cantidad"]
        return resultado

    def _pico_de_demanda(self, inicio, fin, otras):
        """
        Máximo de unidades de cada material que piden A LA VEZ las otras
        sesiones dentro de la franja.

        No basta con sumar todas las que se solapan con la franja: si una va
        de 9 a 10 y otra de 12 a 13, las dos tocan la franja de 9 a 13 pero
        nunca coinciden entre ellas. Por eso se mira el momento de más uso:
        el inicio de la franja y el inicio de cada sesión dentro de ella.

        Devuelve {id_material: (unidades, [ids de sesión que las piden])}.
        """
        material = self._material_de([s["id_sesion"] for s in otras])
        instantes = {inicio} | {s["hora_inicio_sesion"] for s in otras if s["hora_inicio_sesion"] > inicio}
        pico = {}
        for t in instantes:
            if not (inicio <= t < fin):
                continue
            activas = [s for s in otras if s["hora_inicio_sesion"] <= t < s["hora_fin_sesion"]]
            suma = {}
            for s in activas:
                for id_mat, cant in material[s["id_sesion"]].items():
                    unidades, ids = suma.get(id_mat, (0, []))
                    suma[id_mat] = (unidades + cant, ids + [s["id_sesion"]])
            for id_mat, (unidades, ids) in suma.items():
                if unidades > pico.get(id_mat, (0, []))[0]:
                    pico[id_mat] = (unidades, ids)
        return pico

    # ------------------------------------------------------------------
    # API del contrato
    # ------------------------------------------------------------------

    def libres(self, fecha, inicio, fin, excluir_sesion=None):
        """
        Material no consumible y unidades libres en esa franja.

        excluir_sesion: al editar una sesión, su id, para que no se cuente
        a sí misma.

        Devuelve una lista de diccionarios ordenada por categoría y nombre:
            id_material, nombre_material, nombre_categoria,
            disponibles  (stock - en reparación)
            pedidas      (pico de lo que piden las otras sesiones a la vez)
            libres       (disponibles - pedidas; puede ser negativo)
        """
        otras = self._sesiones_solapadas(fecha, inicio, fin, excluir_sesion)
        pico = self._pico_de_demanda(inicio, fin, otras)
        sql = """
            SELECT m.id_material, m.nombre_material, c.nombre_categoria,
                   m.stock_total - m.en_reparacion AS disponibles
            FROM material m
            JOIN categoria c ON c.id_categoria = m.id_categoria
            WHERE m.es_consumible = 0
            ORDER BY c.nombre_categoria, m.nombre_material
        """
        resultado = []
        for f in self.con.execute(sql):
            fila = dict(f)
            fila["pedidas"] = pico.get(fila["id_material"], (0, []))[0]
            fila["libres"] = fila["disponibles"] - fila["pedidas"]
            resultado.append(fila)
        return resultado

    def espacio_ocupado(self, id_espacio, fecha, inicio, fin, excluir_sesion=None):
        """
        Sesiones que ocupan ese espacio en esa franja.
        Lista vacía si está libre o si el espacio no comprueba solapes.
        """
        comprueba = self.con.execute(
            "SELECT comprueba_solape FROM espacio WHERE id_espacio = ?", (id_espacio,)
        ).fetchone()
        if comprueba is None or comprueba[0] == 0:
            return []
        return [
            s["id_sesion"]
            for s in self._sesiones_solapadas(fecha, inicio, fin, excluir_sesion)
            if s["id_espacio"] == id_espacio
        ]

    def comprobar(self, fecha, inicio, fin, id_espacio, material, excluir_sesion=None):
        """
        Comprueba una sesión (guardada o todavía en el formulario).

        material: {id_material: cantidad} que pide la sesión.

        Devuelve:
            semaforo     'verde', 'ambar' o 'rojo'
            espacio      ids de las sesiones que ocupan el mismo espacio
            faltas       [{id_material, nombre_material, pide, libres, falta, sesiones}]
            al_limite    [{id_material, nombre_material, pide, libres, sesiones}]

        Regla del semáforo:
            rojo   falta algún material o el espacio está ocupado
            ámbar  no falta nada, pero algún material se agota justo y otra
                   sesión a la misma hora también lo usa
            verde  en el resto de casos (agotar un material que nadie más
                   pide a esa hora no es un riesgo)
        """
        libres = {f["id_material"]: f for f in self.libres(fecha, inicio, fin, excluir_sesion)}
        otras = self._sesiones_solapadas(fecha, inicio, fin, excluir_sesion)
        pico = self._pico_de_demanda(inicio, fin, otras)

        faltas, al_limite = [], []
        for id_mat, pide in material.items():
            info = libres.get(id_mat)
            if info is None:          # consumible: no se controla
                continue
            quedan = info["libres"] - pide
            sesiones = pico.get(id_mat, (0, []))[1]
            if quedan < 0:
                faltas.append({
                    "id_material": id_mat, "nombre_material": info["nombre_material"],
                    "pide": pide, "libres": info["libres"], "falta": -quedan,
                    "sesiones": sesiones,
                })
            elif quedan == 0 and sesiones:
                al_limite.append({
                    "id_material": id_mat, "nombre_material": info["nombre_material"],
                    "pide": pide, "libres": info["libres"], "sesiones": sesiones,
                })

        espacio = self.espacio_ocupado(id_espacio, fecha, inicio, fin, excluir_sesion)
        if faltas or espacio:
            semaforo = "rojo"
        elif al_limite:
            semaforo = "ambar"
        else:
            semaforo = "verde"
        return {"semaforo": semaforo, "espacio": espacio, "faltas": faltas, "al_limite": al_limite}

    def comprobar_sesion(self, id_sesion):
        """comprobar() para una sesión ya guardada. None si no existe."""
        s = self.con.execute(
            """SELECT fecha_sesion, hora_inicio_sesion, hora_fin_sesion, id_espacio, estado
               FROM sesion WHERE id_sesion = ?""",
            (id_sesion,),
        ).fetchone()
        if s is None:
            return None
        if s["estado"] == "cancelada":
            return {"semaforo": "cancelada", "espacio": [], "faltas": [], "al_limite": []}
        material = self._material_de([id_sesion])[id_sesion]
        return self.comprobar(
            s["fecha_sesion"], s["hora_inicio_sesion"], s["hora_fin_sesion"],
            s["id_espacio"], material, excluir_sesion=id_sesion,
        )

    def semaforo(self, id_sesion):
        """'verde', 'ambar', 'rojo' o 'cancelada'. None si la sesión no existe."""
        r = self.comprobar_sesion(id_sesion)
        return r["semaforo"] if r else None

    def semaforos_semana(self, fecha_lunes):
        """{id_sesion: color} para todas las sesiones de la semana."""
        lunes = date.fromisoformat(str(fecha_lunes))
        ids = [
            f[0] for f in self.con.execute(
                "SELECT id_sesion FROM sesion WHERE fecha_sesion BETWEEN ? AND ?",
                (lunes.isoformat(), (lunes + timedelta(days=6)).isoformat()),
            )
        ]
        return {i: self.semaforo(i) for i in ids}

    def conflictos(self, fecha_ini, fecha_fin):
        """
        Lista de solapes entre dos fechas, sin repetir el mismo conflicto
        una vez por cada sesión implicada. Cada elemento:

            tipo         'material' o 'espacio'
            fecha
            sesiones     ids de las sesiones implicadas (ordenados)
            id_material, nombre_material, falta      (solo tipo material)
            id_espacio, nombre_espacio               (solo tipo espacio)
        """
        sesiones = self.con.execute(
            """SELECT s.id_sesion, s.fecha_sesion, s.id_espacio, e.nombre_espacio
               FROM sesion s JOIN espacio e ON e.id_espacio = s.id_espacio
               WHERE s.fecha_sesion BETWEEN ? AND ? AND s.estado != 'cancelada'
               ORDER BY s.fecha_sesion, s.hora_inicio_sesion""",
            (str(fecha_ini), str(fecha_fin)),
        ).fetchall()

        vistos, resultado = set(), []
        for s in sesiones:
            r = self.comprobar_sesion(s["id_sesion"])
            for f in r["faltas"]:
                implicadas = tuple(sorted([s["id_sesion"], *f["sesiones"]]))
                clave = ("material", f["id_material"], implicadas)
                if clave not in vistos:
                    vistos.add(clave)
                    resultado.append({
                        "tipo": "material", "fecha": s["fecha_sesion"], "sesiones": list(implicadas),
                        "id_material": f["id_material"], "nombre_material": f["nombre_material"],
                        "falta": f["falta"],
                    })
            if r["espacio"]:
                implicadas = tuple(sorted([s["id_sesion"], *r["espacio"]]))
                clave = ("espacio", s["id_espacio"], implicadas)
                if clave not in vistos:
                    vistos.add(clave)
                    resultado.append({
                        "tipo": "espacio", "fecha": s["fecha_sesion"], "sesiones": list(implicadas),
                        "id_espacio": s["id_espacio"], "nombre_espacio": s["nombre_espacio"],
                    })
        return resultado
