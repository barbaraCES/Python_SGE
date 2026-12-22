# main.py (raíz del proyecto)
from bd.conexion import Conexion
from bd.repositorios import MaterialRepo, SesionRepo, PlantillaRepo
from bd.disponibilidad import Disponibilidad
from bd.estadisticas import Estadisticas
from interfaz.ventana_principal import VentanaPrincipal   # la clase de Ruba


def main():
    conexion = Conexion()                 # abre o crea datos/stock.db
    try:
        app = VentanaPrincipal(
            materiales=MaterialRepo(conexion),
            sesiones=SesionRepo(conexion),
            plantillas=PlantillaRepo(conexion),
            disponibilidad=Disponibilidad(conexion),
            estadisticas=Estadisticas(conexion),
        )
        app.mainloop()                    # la app funciona hasta que se cierra la ventana
    finally:
        conexion.cerrar()                 # se cierra siempre, aunque haya un error


if __name__ == "__main__":
    main()