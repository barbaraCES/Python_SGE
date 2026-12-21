-- =============================================================
-- Proyecto Python SGE · Bloque A · datos_ejemplo.sql
-- Datos de prueba sacados de las hojas de práctica reales del CES
-- (01. AMV, IS 01, 04. DSLR, PDH 10 NOTICIA, CA 01 CASTING, VINILOS)
--
-- Conflictos preparados para la demo (semana del 7 al 11 de diciembre):
--   · Espacio:  miércoles 9, Plató 1 → Vinilos (11:35-14:15) y AMV (12:30-14:15)
--   · Material: jueves 10 → DSLR + Noticia x2 equipos piden 4 trípodes de vídeo
--               y solo hay 3 disponibles (4 de stock, 1 en reparación)
--   · Al límite: jueves 10 → antorchas LED: se piden 5 y hay 5 disponibles
--   · Falso conflicto: jueves 10, Noticia y Casting recogen a la vez en el
--               Dto. técnico, que no comprueba solapes → no debe salir en rojo
--   · Cancelada: jueves 10, una DSLR cancelada en el Plató 9 no cuenta
-- =============================================================

PRAGMA foreign_keys = ON;

BEGIN TRANSACTION;

-- -------------------------------------------------------------
-- CATÁLOGO
-- -------------------------------------------------------------

INSERT INTO titulacion (id_titulacion, nombre_titulacion) VALUES
    (1, 'Técnico en Vídeo, Disc-Jockey y Sonido'),
    (2, 'Técnico Superior en Sonido para Audiovisuales y Espectáculos'),
    (3, 'Técnico Superior en Realización de Proyectos Audiovisuales y Espectáculos');

INSERT INTO modulo (id_modulo, nombre_modulo, id_titulacion) VALUES
    (1, 'Animación musical en vivo', 1),
    (2, 'Animación visual en vivo',  1),
    (3, 'Instalaciones de sonido',   2);

INSERT INTO grupo (id_grupo, codigo_grupo, curso, turno, id_titulacion) VALUES
    (1, 'GMDJ1-1', 'primero', 'diurno',     1),
    (2, 'GMDJ2-1', 'primero', 'vespertino', 1),
    (3, 'GS1-1',   'primero', 'diurno',     2),
    (4, 'GR1-1',   'primero', 'diurno',     3);

INSERT INTO espacio (id_espacio, nombre_espacio, equipamiento_fijo, comprueba_solape) VALUES
    (1, 'Plató 1',      'Dimmers, cuadro de directo, cableado de corriente', 1),
    (2, 'Plató 6',      NULL, 1),
    (3, 'Plató 9',      NULL, 1),
    (4, 'Plató 10',     NULL, 1),
    (5, 'Estudio 4',    NULL, 1),
    (6, 'Dto. técnico', 'Punto de recogida de material para exteriores', 0),
    (7, 'Exteriores',   NULL, 0);

INSERT INTO categoria (id_categoria, nombre_categoria) VALUES
    (1, 'Iluminación'),
    (2, 'Vídeo'),
    (3, 'Sonido'),
    (4, 'Cableado'),
    (5, 'Informática'),
    (6, 'DJ'),
    (7, 'Consumibles');

-- Nombres normalizados: un único nombre por material, kits separados
-- (id, nombre, stock_total, en_reparacion, es_consumible, id_categoria)
INSERT INTO material (id_material, nombre_material, stock_total, en_reparacion, es_consumible, id_categoria) VALUES
    -- Iluminación
    ( 1, 'Controlador Chamsys QuickQ 20',   1, 0, 0, 1),
    ( 2, 'Máquina de humo',                 2, 0, 0, 1),
    ( 3, 'Estrobo',                         2, 0, 0, 1),
    ( 4, 'Foco Fresnel',                    6, 0, 0, 1),
    ( 5, 'Foco PC',                         4, 0, 0, 1),
    ( 6, 'Foco Par 64',                     6, 0, 0, 1),
    ( 7, 'Cabeza móvil Wash',               4, 0, 0, 1),
    ( 8, 'Cabeza móvil Spot',               2, 0, 0, 1),
    ( 9, 'Cabeza móvil Beam',               4, 0, 0, 1),
    (10, 'Barra LED',                       4, 0, 0, 1),
    (11, 'Antorcha LED',                    6, 1, 0, 1),
    (12, 'Pie de antorcha',                 6, 0, 0, 1),
    -- Vídeo
    (13, 'Cámara Canon 750D',               4, 0, 0, 2),
    (14, 'Cámara Panasonic P2',             2, 0, 0, 2),
    (15, 'Cámara DVC PRO HD',               3, 0, 0, 2),
    (16, 'Trípode de vídeo',                4, 1, 0, 2),
    (17, 'Trípode de foto',                 4, 0, 0, 2),
    (18, 'Objetivo 24-105 mm',              2, 0, 0, 2),
    (19, 'Objetivo 50 mm',                  2, 0, 0, 2),
    (20, 'Objetivo 70-200 mm',              2, 0, 0, 2),
    (21, 'Batería LP-E17',                 10, 0, 0, 2),
    (22, 'Cargador LP-E17',                 3, 0, 0, 2),
    (23, 'Batería Panasonic P2',            4, 0, 0, 2),
    (24, 'Batería Anton Bauer',             9, 0, 0, 2),
    (25, 'Mezclador ATEM Studio',           1, 0, 0, 2),
    (26, 'Grabador Blackmagic Video Assist',2, 0, 0, 2),
    (27, 'Monitor de rodaje',               3, 0, 0, 2),
    (28, 'Brazo mágico',                    3, 0, 0, 2),
    (29, 'Televisión',                      3, 0, 0, 2),
    (30, 'Tarjeta SD 64 GB',                6, 0, 0, 2),
    (31, 'Tarjeta SD 16 GB',                6, 0, 0, 2),
    (32, 'Tarjeta P2 16 GB',                6, 0, 0, 2),
    (33, 'Funda de agua universal',         3, 0, 0, 2),
    (34, 'Maletín de transporte de cámara', 3, 0, 0, 2),
    -- Sonido
    (35, 'Consola Allen & Heath SQ5',       1, 0, 0, 3),
    (36, 'Altavoz PA RCF ART7 15"',         2, 0, 0, 3),
    (37, 'Monitor de suelo RCF ART3 10"',   4, 0, 0, 3),
    (38, 'Micrófono Shure SM58',            6, 0, 0, 3),
    (39, 'Micrófono AKG C1000',             2, 0, 0, 3),
    (40, 'Micrófono dinámico de mano',      8, 0, 0, 3),
    (41, 'Micrófono de corbata con cable',  4, 0, 0, 3),
    (42, 'Cortavientos de micrófono',       6, 0, 0, 3),
    (43, 'Pie de micro',                    8, 0, 0, 3),
    (44, 'Auriculares',                    10, 0, 0, 3),
    (45, 'Mesa Soundcraft FX16',            3, 0, 0, 3),
    (46, 'Mesa Behringer de maleta',        1, 0, 0, 3),
    (47, 'Compresor DBX 266XS',             4, 0, 0, 3),
    (48, 'Ecualizador DBX 1236',            4, 0, 0, 3),
    (49, 'Procesador de efectos',           4, 0, 0, 3),
    (50, 'Altavoz autoamplificado RCF',    10, 0, 0, 3),
    (51, 'Altavoz autoamplificado Fostex',  4, 0, 0, 3),
    (52, 'Interfaz de audio Behringer 1616',1, 0, 0, 3),
    (53, 'Reproductor Numark MP103 USB',    4, 0, 0, 3),
    -- DJ
    (54, 'Plato de vinilo Technics 1200',   4, 0, 0, 6),
    (55, 'Mesa Pioneer DJM-900NXS2',        2, 0, 0, 6),
    (56, 'Reproductor Pioneer CDJ',         4, 0, 0, 6),
    (57, 'Interfaz Traktor Scratch',        2, 0, 0, 6),
    (58, 'Mesa DJ portátil',                2, 0, 0, 6),
    -- Cableado
    (59, 'Cable DMX',                      20, 0, 0, 4),
    (60, 'Cable SDI 3 m',                   4, 0, 0, 4),
    (61, 'Cable SDI 5 m',                   6, 0, 0, 4),
    (62, 'Cable SDI 10 m',                  2, 0, 0, 4),
    (63, 'Cable HDMI 15 m',                 1, 0, 0, 4),
    (64, 'Cable HDMI corto',                6, 0, 0, 4),
    (65, 'Cable mini HDMI-HDMI',            3, 0, 0, 4),
    (66, 'Adaptador HDMI',                  4, 0, 0, 4),
    (67, 'Cable ethernet',                  4, 0, 0, 4),
    (68, 'Cable XLR macho-hembra',         30, 0, 0, 4),
    (69, 'Cable Jack-XLR macho',           10, 0, 0, 4),
    (70, 'Cable TRS-TRS',                   8, 0, 0, 4),
    (71, 'Cable de inserto',               12, 0, 0, 4),
    (72, 'Cable BNC 3-5 m con punta RCA',   6, 0, 0, 4),
    (73, 'Baúl de cables pequeño',          2, 0, 0, 4),
    (74, 'Regleta 2 m',                     8, 0, 0, 4),
    -- Informática
    (75, 'Portátil Mac',                    2, 0, 0, 5),
    (76, 'Portátil Toshiba',                2, 0, 0, 5),
    (77, 'Portátil Acer',                   3, 0, 0, 5),
    (78, 'Portátil de volcado',             3, 0, 0, 5),
    -- Consumibles (no se controla su stock)
    (79, 'Cinta de papel',                  0, 0, 1, 7);

-- -------------------------------------------------------------
-- PLANTILLAS
-- -------------------------------------------------------------

INSERT INTO plantilla_practica (id_plantilla_P, codigo_plantilla_P, nombre_plantilla_P, tipo, id_modulo) VALUES
    (1, 'M01 AMV', NULL,                       'clases prácticas', 1),   -- hoja real (sin nombre)
    (2, 'IS 01',   'Montaje mesas analógicas', 'clases prácticas', 3),   -- hoja real
    (3, '04 DSLR', 'Operativa DSLR',           'clases prácticas', 2),
    (4, 'PDH 10',  'Noticia',                  'clases prácticas', NULL), -- la hoja solo indica el área
    (5, 'CA 01',   'Casting',                  'clases prácticas', NULL), -- la hoja solo indica el área
    (6, 'VINILOS', 'Vinilos',                  'clases prácticas', 1);

-- (id_plantilla_P, id_material, cantidad, nota)
INSERT INTO plantilla_material (id_plantilla_P, id_material, cantidad, nota) VALUES
    -- 1 · M01 AMV — iluminación
    (1,  1,  1, NULL),
    (1,  2,  1, NULL),
    (1,  3,  1, NULL),
    (1,  4,  2, NULL),
    (1,  5,  2, NULL),
    (1,  6,  1, NULL),
    (1,  7,  2, NULL),
    (1,  8,  1, NULL),
    (1,  9,  2, NULL),
    (1, 10,  2, NULL),
    (1, 59, 10, NULL),
    (1, 79,  1, 'Sin cantidad en la hoja: revisar'),
    -- 1 · M01 AMV — vídeo (kits separados)
    (1, 13,  2, 'En la hoja, kit con trípode, adaptador HDMI y baterías'),
    (1, 14,  1, 'En la hoja: CAMAMARA PANASONIC P2'),
    (1, 16,  3, '2 para las DSLR y 1 para la P2'),
    (1, 66,  2, NULL),
    (1, 21,  2, 'Sin cantidad en la hoja: revisar'),
    (1, 23,  2, NULL),
    (1, 60,  2, NULL),
    (1, 61,  4, NULL),
    (1, 62,  2, NULL),
    (1, 63,  1, NULL),
    (1, 64,  1, NULL),
    (1, 25,  1, 'Kit de control de realización'),
    (1, 76,  1, 'Unidad: Toshiba 2'),
    (1, 67,  1, NULL),
    (1, 26,  1, 'Con monitor y cable de corriente'),
    (1, 30,  2, NULL),
    (1, 75,  1, 'Con Resolume'),
    -- 1 · M01 AMV — sonido
    (1, 35,  1, NULL),
    (1, 36,  2, NULL),
    (1, 37,  2, NULL),
    (1, 68, 10, NULL),
    (1, 38,  1, 'Con pinza'),
    (1, 39,  1, NULL),
    (1, 43,  2, NULL),
    (1, 58,  1, NULL),

    -- 2 · IS 01 Montaje mesas analógicas
    (2, 73,  2, NULL),
    (2, 45,  3, NULL),
    (2, 46,  1, NULL),
    (2, 47,  4, NULL),
    (2, 48,  4, NULL),
    (2, 53,  4, NULL),
    (2, 71, 12, NULL),
    (2, 49,  4, NULL),
    (2, 70,  4, NULL),
    (2, 50,  8, NULL),
    (2, 52,  1, 'En la hoja: BERHINGER FCE 1616'),
    (2, 75,  1, 'Con Pro Tools'),
    (2, 51,  4, 'En la hoja: FOXTES'),
    (2, 40,  4, NULL),
    (2, 44,  4, NULL),
    (2, 69,  8, NULL),

    -- 3 · 04 DSLR
    (3, 16,  2, NULL),
    (3, 13,  2, NULL),
    (3, 18,  1, NULL),
    (3, 19,  1, NULL),
    (3, 20,  1, NULL),
    (3, 31,  2, NULL),
    (3, 21,  4, NULL),
    (3, 22,  1, NULL),
    (3, 29,  1, NULL),
    (3, 65,  1, NULL),
    (3, 11,  2, 'Con baterías'),
    (3, 12,  2, NULL),

    -- 4 · PDH 10 Noticia (cantidades por equipo)
    (4, 15,  1, NULL),
    (4, 16,  1, 'Con estafa y cangrejo'),
    (4, 27,  1, 'Con 4 baterías'),
    (4, 28,  1, NULL),
    (4, 72,  2, NULL),
    (4, 24,  3, NULL),
    (4, 40,  1, NULL),
    (4, 42,  1, NULL),
    (4, 68,  2, 'De 3 a 5 m'),
    (4, 44,  1, 'Con conector minijack'),
    (4, 11,  1, 'O maleta de LED: elegir una al crear la sesión'),
    (4, 74,  2, NULL),
    (4, 33,  1, NULL),
    (4, 34,  1, NULL),
    (4, 32,  2, NULL),
    (4, 78,  1, NULL),
    (4, 41,  1, NULL),

    -- 5 · CA 01 Casting
    (5, 13,  1, NULL),
    (5, 31,  1, 'En la hoja: tarjeta SD sin capacidad'),
    (5, 17,  1, NULL),
    (5, 11,  1, NULL),

    -- 6 · Vinilos
    (6, 54,  2, NULL),
    (6, 55,  1, 'En la hoja: cabina móvil con DJM 900 y CDJ'),
    (6, 56,  1, NULL),
    (6, 57,  1, NULL),
    (6, 29,  1, NULL),
    (6, 64,  1, NULL),
    (6, 77,  1, 'Unidad: Acer 3'),
    (6, 50,  1, 'Sin cantidad en la hoja: revisar');

-- -------------------------------------------------------------
-- SESIONES (dos semanas: 1-4 y 9-11 de diciembre de 2026)
-- -------------------------------------------------------------

INSERT INTO sesion (id_sesion, fecha_sesion, hora_inicio_sesion, hora_fin_sesion, profesor, estado, num_equipos, id_plantilla_P, id_espacio, id_grupo) VALUES
    -- Semana 1: todo confirmado, sin conflictos
    ( 1, '2026-12-01', '08:30', '14:15', 'César Cameno y Miguel Suárez', 'confirmada', 1, 3, 3, 1),
    ( 2, '2026-12-02', '11:35', '14:15', 'Ulises Carbonel',              'confirmada', 1, 6, 2, 1),
    ( 3, '2026-12-03', '08:30', '14:15', 'Rafael Álvarez',               'confirmada', 1, 4, 6, 4),
    ( 4, '2026-12-04', '11:35', '14:15', 'Agustín Infante',              'confirmada', 1, 1, 1, 2),  -- hoja real
    ( 5, '2026-12-04', '15:15', '17:55', 'Alberto García',               'confirmada', 1, 2, 1, 3),  -- hoja real
    -- Semana 2: conflictos para la demo
    ( 6, '2026-12-09', '11:35', '14:15', 'Ulises Carbonel',              'pendiente',  1, 6, 1, 1),  -- espacio: choca con la 7
    ( 7, '2026-12-09', '12:30', '14:15', 'Agustín Infante',              'pendiente',  1, 1, 1, 2),  -- espacio: choca con la 6
    ( 8, '2026-12-10', '08:30', '14:15', 'César Cameno',                 'pendiente',  1, 3, 3, 1),  -- trípodes: 2
    ( 9, '2026-12-10', '11:10', '14:15', 'Rafael Álvarez',               'pendiente',  2, 4, 6, 4),  -- trípodes: 1 x 2 equipos
    (10, '2026-12-10', '10:00', '12:00', 'Mario Schoendorff',            'borrador',   1, 5, 6, 4),  -- Dto. técnico a la vez que la 9
    (11, '2026-12-10', '09:00', '11:00', 'Miguel Suárez',                'cancelada',  1, 3, 3, 1),  -- cancelada: no cuenta
    (12, '2026-12-11', '11:35', '14:15', 'Agustín Infante',              'borrador',   1, 1, 1, 2);

-- Material de cada sesión: copia de su plantilla multiplicada por num_equipos
-- (es lo mismo que hará la aplicación al crear una sesión)
INSERT INTO sesion_material (id_sesion, id_material, cantidad)
SELECT s.id_sesion, pm.id_material, pm.cantidad * s.num_equipos
FROM sesion s
JOIN plantilla_material pm ON pm.id_plantilla_P = s.id_plantilla_P;

COMMIT;
