from neo4j import GraphDatabase
import os
from typing import Dict, List, Any, Optional
import contextlib

# --- CONFIGURACIÓN NEO4J ---
NEO4J_CONFIG = {
    "uri": os.getenv("NEO4J_URI", "bolt://localhost:7687"),
    "user": os.getenv("NEO4J_USER", "neo4j"),
    "password": os.getenv("NEO4J_PASSWORD", "password"),
    "max_connection_lifetime": 3600,  # ✅ 1 hora máximo
    "max_connection_pool_size": 10,   # ✅ Límite de conexiones
}

class Neo4jManager:
    def __init__(self):
        self.driver = GraphDatabase.driver(
            NEO4J_CONFIG["uri"], 
            auth=(NEO4J_CONFIG["user"], NEO4J_CONFIG["password"]),
            max_connection_lifetime=NEO4J_CONFIG["max_connection_lifetime"],
            max_connection_pool_size=NEO4J_CONFIG["max_connection_pool_size"]
        )
    
    def close(self):
        """Cerrar driver completamente"""
        if self.driver:
            self.driver.close()
    
    @contextlib.contextmanager
    def _get_session(self):
        """Context manager para sesiones - CIERRA AUTOMÁTICAMENTE"""
        session = self.driver.session()
        try:
            yield session
        finally:
            session.close()  # ✅ SIEMPRE se cierra
    
    def ejecutar_consulta(self, query: str, params: Dict = None) -> List[Dict]:
        """Ejecutar consulta Cypher con manejo seguro de sesiones"""
        with self._get_session() as session:
            result = session.run(query, params or {})
            return [dict(record) for record in result]
    
    def obtener_conocimiento_etapa(self, nombre_etapa: str) -> Dict[str, Any]:
        """Obtener todo el conocimiento de una etapa específica - CON MANEJO DE ERRORES MEJORADO"""
        try:
            query = """
            MATCH (etapa:EtapaProceso {nombre: $nombre_etapa})
            OPTIONAL MATCH (etapa)<-[:APLICA_A]-(param:ParametroCalidad)
            OPTIONAL MATCH (etapa)<-[:USA_EN]-(equipo:Equipo)
            
            RETURN 
                etapa.nombre AS etapa,
                etapa.descripcion AS descripcion,
                etapa.datos_requeridos AS datos_requeridos,
                etapa.buenas_practicas AS buenas_practicas,
                collect(DISTINCT {parametro: param.nombre, rango: param.rango_optimo, unidad: param.unidad}) AS parametros,
                collect(DISTINCT {equipo: equipo.nombre, estado: equipo.estado_mantenimiento}) AS equipos
            """
            resultados = self.ejecutar_consulta(query, {"nombre_etapa": nombre_etapa})
            
            if resultados and resultados[0]:
                conocimiento = resultados[0]
                # Asegurar que siempre tengamos arrays, incluso si están vacíos
                conocimiento['parametros'] = conocimiento.get('parametros', []) or []
                conocimiento['equipos'] = conocimiento.get('equipos', []) or []
                return conocimiento
            else:
                return {
                    'etapa': nombre_etapa,
                    'descripcion': f'Información no disponible para {nombre_etapa}',
                    'parametros': [],
                    'equipos': []
                }
                
        except Exception as e:
            print(f"⚠️  Error en Neo4j para etapa '{nombre_etapa}': {e}")
            return {
                'etapa': nombre_etapa,
                'descripcion': f'Información temporalmente no disponible',
                'parametros': [],
                'equipos': []
            }
    
    def obtener_solucion_problema(self, problema: str) -> List[Dict]:
        """Obtener soluciones para un problema específico"""
        query = """
        MATCH (param:ParametroCalidad)
        WHERE toLower(param.nombre) CONTAINS toLower($problema) 
        OR toLower(param.descripcion) CONTAINS toLower($problema)
        
        OPTIONAL MATCH (param)-[:PUEDE_FALLAR_POR]->(causa:CausaPosible)
        OPTIONAL MATCH (causa)-[:SE_SOLUCIONA_CON]->(solucion:AccionCorrectiva)
        OPTIONAL MATCH (param)-[:SOLUCION_INMEDIATA]->(solucion_inmediata:AccionCorrectiva)
        
        RETURN 
            param.nombre AS parametro,
            param.rango_optimo AS rango_optimo,
            collect(DISTINCT causa.descripcion) AS causas_posibles,
            collect(DISTINCT solucion.descripcion) AS soluciones,
            collect(DISTINCT solucion_inmediata.descripcion) AS soluciones_inmediatas
        """
        return self.ejecutar_consulta(query, {"problema": problema})
    
    def obtener_siguiente_etapa(self, etapa_actual: str) -> Optional[str]:
        """Obtener la etapa siguiente a la actual"""
        query = """
        MATCH (actual:EtapaProceso {nombre: $etapa_actual})-[:ANTECEDE_A]->(siguiente:EtapaProceso)
        RETURN siguiente.nombre AS siguiente_etapa
        LIMIT 1
        """
        resultados = self.ejecutar_consulta(query, {"etapa_actual": etapa_actual})
        return resultados[0]["siguiente_etapa"] if resultados else None

# Instancia global
neo4j_db = Neo4jManager()