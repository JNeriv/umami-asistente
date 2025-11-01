-- Crear base de datos (si no existe)
CREATE DATABASE IF NOT EXISTS micesari CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE micesari;

-- =========================================================
-- 1️⃣ TABLAS BASE DEL SISTEMA
-- =========================================================

-- Tabla: Controlador
CREATE TABLE Controlador (
  ID_Controlador INT AUTO_INCREMENT PRIMARY KEY,
  Estado ENUM('activo','inactivo') NOT NULL,
  Fecha_Ultima_Actualizacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  Modo_Operativo ENUM('comienzo','proceso','fin') NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Interfaz_Usuario
CREATE TABLE Interfaz_Usuario (
  ID_Interfaz INT AUTO_INCREMENT PRIMARY KEY,
  Fecha_Acceso TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  Usuario_Acceso VARCHAR(50) NOT NULL,
  Acciones_Realizadas TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Registro_Actividad (nodo central)
CREATE TABLE Registro_Actividad (
  ID_Registro INT AUTO_INCREMENT PRIMARY KEY,
  Fecha_Registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  Datos_Registrados TEXT NOT NULL,
  ID_Controlador INT,
  ID_Interfaz INT,
  FOREIGN KEY (ID_Controlador) REFERENCES Controlador(ID_Controlador)
    ON DELETE SET NULL ON UPDATE CASCADE,
  FOREIGN KEY (ID_Interfaz) REFERENCES Interfaz_Usuario(ID_Interfaz)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Sensor
CREATE TABLE Sensor (
  ID_Sensor INT AUTO_INCREMENT PRIMARY KEY,
  Fecha_Control TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  Valor_Medido DECIMAL(10,2) NOT NULL,
  Tipo_Sensor VARCHAR(50) NOT NULL,
  ID_Registro INT,
  FOREIGN KEY (ID_Registro) REFERENCES Registro_Actividad(ID_Registro)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Actuador
CREATE TABLE Actuador (
  ID_Actuador INT AUTO_INCREMENT PRIMARY KEY,
  Tipo_Actuador VARCHAR(50) NOT NULL,
  Estado ENUM('encendido','apagado','inverso') NOT NULL,
  ID_Registro INT,
  FOREIGN KEY (ID_Registro) REFERENCES Registro_Actividad(ID_Registro)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Datos_Climaticos
CREATE TABLE Datos_Climaticos (
  ID_Clima INT AUTO_INCREMENT PRIMARY KEY,
  Fecha_Registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  Temperatura_Ambiental DECIMAL(5,2) NOT NULL,
  Temperatura_Max DECIMAL(5,2) NOT NULL,
  Temperatura_Min DECIMAL(5,2) NOT NULL,
  Velocidad_Viento DECIMAL(5,2),
  Orientacion_Viento VARCHAR(10),
  Presencia_Heladas TINYINT(1) DEFAULT 0,
  Presencia_Nieve TINYINT(1) DEFAULT 0,
  Cant_Lluvia DECIMAL(5,2),
  Probabilidad_Lluvia DECIMAL(5,2),
  Estacion_Ano VARCHAR(10) NOT NULL,
  ID_Registro INT,
  FOREIGN KEY (ID_Registro) REFERENCES Registro_Actividad(ID_Registro)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Alarma
CREATE TABLE Alarma (
  ID_Alarma INT AUTO_INCREMENT PRIMARY KEY,
  Tipo_Alarma VARCHAR(50) NOT NULL,
  Estado ENUM('activa','inactiva') NOT NULL,
  Fecha_Activacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  Descripcion_Incidente TEXT,
  ID_Registro INT,
  FOREIGN KEY (ID_Registro) REFERENCES Registro_Actividad(ID_Registro)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: parametros_alarmas (auxiliar)
CREATE TABLE parametros_alarmas (
  ID INT AUTO_INCREMENT PRIMARY KEY,
  Tipo_Sensor VARCHAR(50) NOT NULL,
  Limite_Min DECIMAL(10,2) NOT NULL,
  Limite_Max DECIMAL(10,2) NOT NULL,
  Fecha_Actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP,
  Ubicacion VARCHAR(100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =========================================================
-- 2️⃣ TABLAS DE PRODUCCIÓN Y PROCESO
-- =========================================================

-- Tabla: Lote_Produccion
CREATE TABLE Lote_Produccion (
  ID_Lote INT AUTO_INCREMENT PRIMARY KEY,
  Codigo_Lote VARCHAR(20) UNIQUE NOT NULL,
  Fecha_Inicio DATE NOT NULL,
  Fecha_Fin DATE,
  Estado ENUM('en_proceso','finalizado','cancelado') DEFAULT 'en_proceso',
  Observaciones TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Etapa_Produccion
CREATE TABLE Etapa_Produccion (
  ID_Etapa INT AUTO_INCREMENT PRIMARY KEY,
  Nombre_Etapa VARCHAR(50) NOT NULL,
  Descripcion TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Precargar etapas
INSERT INTO Etapa_Produccion (Nombre_Etapa, Descripcion) VALUES
('Pesado y limpieza', 'Pesado de granos secos y limpieza inicial.'),
('Remojo y fermentación láctica', 'Hidratación y ajuste de pH de los granos.'),
('Partido y separación de cáscara', 'Separación manual de cotiledones.'),
('Cocción', 'Hervido para eliminar antinutrientes y ajuste de pH.'),
('Inoculación', 'Aplicación del hongo Rhizopus Oligosporus.'),
('Fermentación sólida', 'Fermentación en bolsas perforadas en incubadora.'),
('Congelación', 'Corte de fermentación y conservación en frío.'),
('Envasado al vacío', 'Sellado y etiquetado del producto final.');

-- Tabla: Registro_Produccion
CREATE TABLE Registro_Produccion (
  ID_RegistroProd INT AUTO_INCREMENT PRIMARY KEY,
  ID_Lote INT,
  ID_Etapa INT,
  Fecha_Registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PH DECIMAL(3,1),
  Temperatura DECIMAL(5,2),
  Tiempo_Remojado DECIMAL(5,2),
  Cantidad_Iniciador DECIMAL(10,2),
  Observaciones TEXT,
  ID_RegistroActividad INT,
  FOREIGN KEY (ID_Lote) REFERENCES Lote_Produccion(ID_Lote)
    ON DELETE CASCADE ON UPDATE CASCADE,
  FOREIGN KEY (ID_Etapa) REFERENCES Etapa_Produccion(ID_Etapa)
    ON DELETE CASCADE ON UPDATE CASCADE,
  FOREIGN KEY (ID_RegistroActividad) REFERENCES Registro_Actividad(ID_Registro)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Materia_Prima
CREATE TABLE Materia_Prima (
  ID_Materia INT AUTO_INCREMENT PRIMARY KEY,
  Tipo_Legumbre VARCHAR(50) NOT NULL,
  Peso_Kg DECIMAL(10,2) NOT NULL,
  Fecha_Registro DATE NOT NULL,
  Proveedor VARCHAR(100),
  ID_Lote INT,
  FOREIGN KEY (ID_Lote) REFERENCES Lote_Produccion(ID_Lote)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla: Stock
CREATE TABLE Stock (
  ID_Stock INT AUTO_INCREMENT PRIMARY KEY,
  ID_Lote INT,
  Fecha_Registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  Cantidad_Kg DECIMAL(10,2) NOT NULL,
  Estado_Producto ENUM('congelado','fermentando','envasado') NOT NULL,
  Ubicacion VARCHAR(100),
  FOREIGN KEY (ID_Lote) REFERENCES Lote_Produccion(ID_Lote)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =========================================================
-- 3️⃣ TABLAS NUEVAS PARA EL CHAT INTELIGENTE
-- =========================================================

-- Tabla para tracking de estado del lote
CREATE TABLE Estado_Lote (
  ID_Estado INT AUTO_INCREMENT PRIMARY KEY,
  ID_Lote INT,
  ID_Etapa_Actual INT,
  Fecha_Inicio_Etapa TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  Completado TINYINT(1) DEFAULT 0,
  Datos_Pendientes TINYINT(1) DEFAULT 0,
  Ultimo_Recordatorio TIMESTAMP NULL,
  FOREIGN KEY (ID_Lote) REFERENCES Lote_Produccion(ID_Lote),
  FOREIGN KEY (ID_Etapa_Actual) REFERENCES Etapa_Produccion(ID_Etapa)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla para conversaciones del chat
CREATE TABLE Chat_Conversaciones (
  ID_Conversacion INT AUTO_INCREMENT PRIMARY KEY,
  ID_Lote INT,
  Mensaje_Usuario TEXT NOT NULL,
  Respuesta_Sistema TEXT NOT NULL,
  Intencion_Detectada VARCHAR(100),
  Fecha_Conversacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ID_Lote) REFERENCES Lote_Produccion(ID_Lote)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla para parámetros de proceso por etapa
CREATE TABLE Parametros_Etapa (
  ID_Parametro_Etapa INT AUTO_INCREMENT PRIMARY KEY,
  ID_Etapa INT,
  Parametro VARCHAR(50) NOT NULL,
  Valor_Optimo VARCHAR(100),
  Unidad VARCHAR(20),
  FOREIGN KEY (ID_Etapa) REFERENCES Etapa_Produccion(ID_Etapa)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Insertar parámetros específicos por etapa (CORREGIDO - solo IDs 1-8)
INSERT INTO Parametros_Etapa (ID_Etapa, Parametro, Valor_Optimo, Unidad) VALUES
(1, 'Peso_Soja', 'Segun planificacion', 'kg'),
(1, 'Granos_Descartados', 'Minimo posible', '%'),
(2, 'Tiempo_Remojo', '12-18', 'horas'),
(2, 'PH_Remojo', '4.5-5.0', 'pH'),
(3, 'Separacion_Cascara', 'Completa', 'cualitativo'),
(4, 'Tiempo_Coccion', '60', 'minutos'),
(4, 'PH_PostCoccion', '4.5-5.0', 'pH'),
(5, 'Humedad_Superficial', 'Seco al tacto', 'cualitativo'),
(6, 'Cantidad_Iniciador', '5-10', 'g/kg_soja'),
(7, 'Temperatura_Fermentacion', '27-30', '°C'),
(7, 'Tiempo_Fermentacion', '48', 'horas'),
(8, 'Temperatura_Congelacion', '-18 o menor', '°C'),
(8, 'Presion_Vacio', 'Alta', 'mbar');

-- =========================================================
-- 4️⃣ TABLAS PARA REGISTRO DE DATOS POR ETAPA (NUEVAS Y MEJORADAS)
-- =========================================================

-- Tabla para solicitar datos pendientes
CREATE TABLE Datos_Pendientes (
  ID_Dato_Pendiente INT AUTO_INCREMENT PRIMARY KEY,
  ID_Lote INT,
  ID_Etapa INT,
  Parametro_Solicitado VARCHAR(50) NOT NULL,
  Unidad VARCHAR(20),
  Valor_Registrado VARCHAR(100),  -- 🆕 CAMBIADO: DECIMAL(10,2) → VARCHAR(100)
  Fecha_Solicitud TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  Fecha_Registro TIMESTAMP NULL,
  Estado ENUM('pendiente','registrado') DEFAULT 'pendiente',
  FOREIGN KEY (ID_Lote) REFERENCES Lote_Produccion(ID_Lote),
  FOREIGN KEY (ID_Etapa) REFERENCES Etapa_Produccion(ID_Etapa)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla de parámetros por etapa (expandida y MEJORADA)
CREATE TABLE Parametros_Etapa_Completo (
  ID_Parametro_Comp INT AUTO_INCREMENT PRIMARY KEY,
  ID_Etapa INT,
  Parametro VARCHAR(50) NOT NULL,
  Tipo_Dato ENUM('numero','texto','opcion','booleano') DEFAULT 'numero',
  Valor_Optimo VARCHAR(100),
  Unidad VARCHAR(20),
  Descripcion_Amigable VARCHAR(200),
  Obligatorio TINYINT(1) DEFAULT 1,
  Orden_Registro INT DEFAULT 1,
  FOREIGN KEY (ID_Etapa) REFERENCES Etapa_Produccion(ID_Etapa)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Insertar parámetros completos por etapa (VERSIÓN MEJORADA)
INSERT INTO Parametros_Etapa_Completo (ID_Etapa, Parametro, Tipo_Dato, Valor_Optimo, Unidad, Descripcion_Amigable, Obligatorio, Orden_Registro) VALUES
-- Etapa 2: Remojo y fermentación láctica
(2, 'PH_Remojo', 'numero', '4.5-5.0', 'pH', 'Nivel de acidez del agua de remojo', 1, 1),
(2, 'Tiempo_Remojo', 'numero', '12-18', 'horas', 'Tiempo total de hidratación de los granos', 1, 2),
(2, 'Temperatura_Ambiente', 'numero', '20-25', '°C', 'Temperatura del ambiente durante el remojo', 0, 3),

-- Etapa 4: Cocción  
(4, 'PH_PostCoccion', 'numero', '4.5-5.0', 'pH', 'Nivel de acidez después de la cocción', 1, 1),
(4, 'Tiempo_Coccion', 'numero', '60', 'minutos', 'Duración de la cocción', 1, 2),
(4, 'Temperatura_Coccion', 'numero', '100', '°C', 'Temperatura alcanzada durante la cocción', 0, 3),

-- Etapa 5: Inoculación
(5, 'Cantidad_Iniciador', 'numero', '5-10', 'g/kg_soja', 'Cantidad de iniciador por kg de soja', 1, 1),
(5, 'Homogeneidad_Mezcla', 'opcion', 'Buena,Regular,Mala', 'cualitativo', 'Uniformidad de la mezcla del iniciador', 0, 2),

-- Etapa 6: Fermentación
(6, 'Temperatura_Fermentacion', 'numero', '27-30', '°C', 'Temperatura durante la fermentación', 1, 1),
(6, 'Humedad_Ambiente', 'numero', '60-70', '%', 'Humedad relativa del ambiente', 0, 2),
(6, 'Observaciones_Textura', 'texto', 'Micelio blanco uniforme,Manchas oscuras,Textura irregular', 'texto', 'Observaciones sobre la textura del tempeh', 0, 3),

-- Etapa 7: Congelación
(7, 'Temperatura_Congelacion', 'numero', '-18 o menor', '°C', 'Temperatura de congelación', 1, 1),
(7, 'Tiempo_Congelacion', 'numero', '2-4', 'horas', 'Tiempo en congelación', 0, 2),
(7, 'Cantidad_Stock', 'numero', NULL, 'kg', 'Cantidad de producto terminado (en kg)', 1, 3),

-- Etapa 8: Envasado
(8, 'Cantidad_Bolsas', 'numero', NULL, 'unidades', 'Número de bolsas utilizadas', 1, 1),
(8, 'Presion_Vacio', 'opcion', 'Alta,Media,Baja', 'cualitativo', 'Nivel de vacío alcanzado', 0, 2),
(8, 'Integridad_Sellado', 'opcion', 'Correcto,Con fugas,Deficiente', 'cualitativo', 'Calidad del sellado', 1, 3);

-- =========================================================
-- 5️⃣ MEJORAS PARA PARÁMETROS CUALITATIVOS
-- =========================================================

-- Actualizar parámetros cualitativos problemáticos en Parametros_Etapa
UPDATE Parametros_Etapa 
SET Valor_Optimo = 'Completa,Incompleta,Deficiente'
WHERE Parametro = 'Separacion_Cascara' AND ID_Etapa = 3;

UPDATE Parametros_Etapa 
SET Valor_Optimo = 'Buena,Regular,Mala' 
WHERE Parametro = 'Humedad_Superficial' AND ID_Etapa = 5;

-- =========================================================
-- TABLA PARA INVENTARIO DE INSUMOS (AGREGAR AL SCRIPT)
-- =========================================================

-- Tabla: Inventario_Insumos
CREATE TABLE Inventario_Insumos (
  ID_Insumo INT AUTO_INCREMENT PRIMARY KEY,
  Tipo_Insumo VARCHAR(50) NOT NULL,
  Cantidad_Disponible INT NOT NULL DEFAULT 0,
  Unidad VARCHAR(20) NOT NULL,
  Minimo_Stock INT DEFAULT 10,
  Ultima_Actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  Observaciones TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Insertar bolsas de vacío por defecto
INSERT INTO Inventario_Insumos (Tipo_Insumo, Cantidad_Disponible, Unidad, Minimo_Stock, Observaciones) VALUES
('Bolsas vacío', 100, 'unidades', 20, 'Bolsas gofradas para envasado al vacío de tempeh');

-- Índice para búsquedas rápidas
CREATE INDEX idx_insumo_tipo ON Inventario_Insumos(Tipo_Insumo);

-- =========================================================
-- 6️⃣ ÍNDICES PARA OPTIMIZACIÓN
-- =========================================================

-- Índices para búsquedas rápidas en el chat
CREATE INDEX idx_chat_lote ON Chat_Conversaciones(ID_Lote);
CREATE INDEX idx_chat_fecha ON Chat_Conversaciones(Fecha_Conversacion);
CREATE INDEX idx_estado_lote_actual ON Estado_Lote(ID_Lote, ID_Etapa_Actual);
CREATE INDEX idx_lote_codigo ON Lote_Produccion(Codigo_Lote);

-- Índices para joins frecuentes
CREATE INDEX idx_registro_prod_lote ON Registro_Produccion(ID_Lote, ID_Etapa);
CREATE INDEX idx_parametros_etapa ON Parametros_Etapa(ID_Etapa);
CREATE INDEX idx_materia_lote ON Materia_Prima(ID_Lote);
CREATE INDEX idx_stock_lote ON Stock(ID_Lote);

-- Índices nuevos para datos pendientes
CREATE INDEX idx_datos_pendientes_lote ON Datos_Pendientes(ID_Lote, Estado);
CREATE INDEX idx_datos_pendientes_etapa ON Datos_Pendientes(ID_Etapa, Estado);
CREATE INDEX idx_parametros_completo_etapa ON Parametros_Etapa_Completo(ID_Etapa, Orden_Registro);

-- =========================================================
-- FIN DEL SCRIPT
-- =========================================================