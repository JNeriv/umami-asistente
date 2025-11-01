# backend/db_utils.py
import mysql.connector
from mysql.connector import pooling
import os
import time
from typing import Dict, List, Any, Optional
import threading
from contextlib import contextmanager

# --- CONFIGURACIÓN CON POOL MEJORADO ---
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"), 
    "password": os.getenv("DB_PASSWORD", "Matilde*1234"),
    "database": os.getenv("DB_NAME", "micesari"),
    "port": 3307,
    "pool_name": "umami_pool",
    "pool_size": 10,
    "pool_reset_session": True,
    "autocommit": True
}

class DatabaseManager:
    def __init__(self):
        self.connection_pool = None
        self._init_pool()
        self._lock = threading.Lock()
        self.active_connections = 0
    
    def _init_pool(self):
        """Inicializar pool de conexiones"""
        try:
            self.connection_pool = mysql.connector.pooling.MySQLConnectionPool(**DB_CONFIG)
            print(f"✅ Pool de conexiones MySQL inicializado (size: {DB_CONFIG['pool_size']})")
        except Exception as e:
            print(f"❌ Error inicializando pool: {e}")
            self.connection_pool = None
    
    def get_connection(self):
        """✅ MANTENER MÉTODO ORIGINAL - devuelve conexión directa"""
        try:
            if self.connection_pool is None:
                self._init_pool()
            
            conn = self.connection_pool.get_connection()
            self.active_connections += 1
            # print(f"🔗 Conexión obtenida. Activas: {self.active_connections}")
            return conn
            
        except mysql.connector.Error as e:
            print(f"❌ Error obteniendo conexión: {e}")
            time.sleep(1)
            return self.get_connection()
    
    @contextmanager
    def get_connection_context(self):
        """✅ NUEVO: Context manager para uso en transacciones"""
        conn = None
        try:
            conn = self.get_connection()
            yield conn
        finally:
            if conn:
                conn.close()
                self.active_connections -= 1
                # print(f"🔗 Conexión liberada. Activas: {self.active_connections}")
    
    def ejecutar_consulta(self, query: str, params: tuple = None) -> List[Dict]:
        """Ejecutar consulta con cierre automático"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(query, params or ())
            result = cursor.fetchall()
            return result
        except mysql.connector.Error as e:
            print(f"❌ Error MySQL: {e}")
            raise e
        finally:
            # ✅ CERRAR SIEMPRE
            if cursor:
                cursor.close()
            if conn:
                conn.close()
                self.active_connections -= 1
    
    def ejecutar_insercion(self, query: str, params: tuple = None) -> int:
        """Ejecutar inserción con cierre automático"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(query, params or ())
            conn.commit()
            return cursor.lastrowid
        except Exception as e:
            if conn:
                conn.rollback()
            raise e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
                self.active_connections -= 1
    
    def is_connected(self):
        """✅ NUEVO: Verificar si el pool está funcionando"""
        try:
            if self.connection_pool is None:
                return False
            # Probar con una conexión rápida
            conn = self.get_connection()
            if conn and conn.is_connected():
                conn.close()
                self.active_connections -= 1
                return True
            return False
        except:
            return False
    
    def get_pool_status(self):
        """Estado del pool para debugging"""
        return {
            "pool_size": DB_CONFIG["pool_size"],
            "active_connections": self.active_connections,
            "available": DB_CONFIG["pool_size"] - self.active_connections,
            "is_connected": self.is_connected()
        }

# Instancia global
db = DatabaseManager()

# --- FUNCIONES ESPECÍFICAS PARA EL CHAT ---
# backend/db_utils.py - AGREGAR ESTAS FUNCIONES

def obtener_estado_lote_actual() -> Optional[Dict]:
    """Obtener el lote actual - CON UNA SOLA CONSULTA"""
    try:
        query = """
        SELECT 
            l.ID_Lote,
            l.Codigo_Lote, 
            e.Nombre_Etapa, 
            e.ID_Etapa as ID_Etapa_Actual,
            el.Fecha_Inicio_Etapa
        FROM Estado_Lote el
        JOIN Lote_Produccion l ON el.ID_Lote = l.ID_Lote
        JOIN Etapa_Produccion e ON el.ID_Etapa_Actual = e.ID_Etapa
        WHERE el.Completado = 0
        ORDER BY el.Fecha_Inicio_Etapa DESC
        LIMIT 1
        """
        resultados = db.ejecutar_consulta(query)
        
        if resultados:
            print(f"🔧 estado_lote: Lote {resultados[0]['Codigo_Lote']} en etapa {resultados[0]['Nombre_Etapa']}")
            return resultados[0]
        else:
            print("🔧 No hay lote activo")
            return None
            
    except Exception as e:
        print(f"❌ ERROR en obtener_estado_lote_actual: {e}")
        return None

def avanzar_etapa_lote(id_lote: int, nueva_etapa_id: int) -> bool:
    """Avanzar un lote a la siguiente etapa - CON CONTEXT MANAGER"""
    try:
        print(f"🔧 Avanzando lote {id_lote} -> etapa {nueva_etapa_id}")
        
        # ✅ USAR CONTEXT MANAGER PARA TRANSACCIÓN
        with db.get_connection_context() as conn:
            cursor = conn.cursor(dictionary=True)
            
            try:
                # 1. Completar etapa actual
                cursor.execute(
                    "UPDATE Estado_Lote SET Completado = 1 WHERE ID_Lote = %s AND Completado = 0",
                    (id_lote,)
                )
                
                # 2. Crear nueva etapa
                cursor.execute(
                    "INSERT INTO Estado_Lote (ID_Lote, ID_Etapa_Actual, Completado) VALUES (%s, %s, 0)",
                    (id_lote, nueva_etapa_id)
                )
                
                conn.commit()
                print(f"🔧 ¡Etapa avanzada EXITOSAMENTE!")
                return True
                
            except Exception as e:
                conn.rollback()
                print(f"🔧 ERROR en transacción: {e}")
                return False
            finally:
                cursor.close()
        
    except Exception as e:
        print(f"🔧 ERROR avanzando etapa: {e}")
        return False

def crear_nuevo_lote(codigo_lote: str, peso_soja: float, proveedor: str = "ProveedorA") -> int:
    """Crear un nuevo lote de producción"""
    try:
        # Crear lote
        lote_id = db.ejecutar_insercion(
            "INSERT INTO Lote_Produccion (Codigo_Lote, Fecha_Inicio, Estado) VALUES (%s, CURDATE(), 'en_proceso')",
            (codigo_lote,)
        )
        
        # Crear materia prima
        db.ejecutar_insercion(
            "INSERT INTO Materia_Prima (Tipo_Legumbre, Peso_Kg, Fecha_Registro, Proveedor, ID_Lote) VALUES (%s, %s, CURDATE(), %s, %s)",
            ("Soja", peso_soja, proveedor, lote_id)
        )
        
        # Iniciar en etapa 1 (Pesado)
        db.ejecutar_insercion(
            "INSERT INTO Estado_Lote (ID_Lote, ID_Etapa_Actual, Completado) VALUES (%s, 1, 0)",
            (lote_id,)
        )
        
        # Registrar en chat
        db.ejecutar_insercion(
            "INSERT INTO Chat_Conversaciones (ID_Lote, Mensaje_Usuario, Respuesta_Sistema, Intencion_Detectada) VALUES (%s, %s, %s, %s)",
            (lote_id, f"Iniciar lote {codigo_lote}", f"Lote {codigo_lote} creado con {peso_soja}kg de soja", "nuevo_lote")
        )
        
        return lote_id
    except Exception as e:
        print(f"Error creando lote: {e}")
        return None

def obtener_parametros_etapa(id_etapa: int) -> List[Dict]:
    """Obtener parámetros de calidad para una etapa"""
    query = """
    SELECT Parametro, Valor_Optimo, Unidad 
    FROM Parametros_Etapa 
    WHERE ID_Etapa = %s
    """
    return db.ejecutar_consulta(query, (id_etapa,))

def registrar_datos_etapa(id_lote: int, id_etapa: int, datos: Dict) -> bool:
    """Registrar datos de producción para una etapa"""
    try:
        db.ejecutar_insercion(
            """INSERT INTO Registro_Produccion 
            (ID_Lote, ID_Etapa, PH, Temperatura, Tiempo_Remojado, Cantidad_Iniciador, Observaciones) 
            VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (id_lote, id_etapa, datos.get('ph'), datos.get('temperatura'), 
             datos.get('tiempo_remojado'), datos.get('cantidad_iniciador'), datos.get('observaciones'))
        )
        return True
    except Exception as e:
        print(f"Error registrando datos: {e}")
        return False