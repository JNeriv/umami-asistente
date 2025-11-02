from neo4j import GraphDatabase
import os
from typing import Dict, List, Any, Optional
import contextlib
import subprocess
import re

# --- CONFIGURACIÓN NEO4J ---
NEO4J_CONFIG = {
    "uri": os.getenv("NEO4J_URI", "bolt://localhost:7687"),
    "user": os.getenv("NEO4J_USER", "neo4j"),
    "password": os.getenv("NEO4J_PASSWORD", "password"),
    "max_connection_lifetime": 3600,
    "max_connection_pool_size": 10,
}

class Neo4jManager:
    def __init__(self):
        self.driver = GraphDatabase.driver(
            NEO4J_CONFIG["uri"], 
            auth=(NEO4J_CONFIG["user"], NEO4J_CONFIG["password"]),
            max_connection_lifetime=NEO4J_CONFIG["max_connection_lifetime"],
            max_connection_pool_size=NEO4J_CONFIG["max_connection_pool_size"]
        )
        self.mistral_process = None
    
    def close(self):
        if self.driver:
            self.driver.close()
    
    @contextlib.contextmanager
    def _get_session(self):
        session = self.driver.session()
        try:
            yield session
        finally:
            session.close()

    def consultar_mistral_rapido(self, prompt: str) -> str:
        """Versión más rápida manteniendo el proceso abierto"""
        try:
            if self.mistral_process is None:
                # Iniciar proceso una sola vez
                self.mistral_process = subprocess.Popen(
                    ["ollama", "run", "mistral"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    bufsize=1 
                )
            
            # Enviar prompt
            self.mistral_process.stdin.write(prompt + "\n")
            self.mistral_process.stdin.flush()
            
            # Leer respuesta
            respuesta = ""
            while True:
                linea = self.mistral_process.stdout.readline()
                if not linea or linea.strip() == "":
                    break
                respuesta += linea
            
            return respuesta.strip()
            
        except Exception as e:
            print(f"❌ Error consultando Mistral: {e}")
            return "Error temporal con el asistente IA"

    def ejecutar_consulta(self, query: str, params: Dict = None) -> List[Dict]:
        with self._get_session() as session:
            result = session.run(query, params or {})
            return [dict(record) for record in result]
    
    def obtener_conocimiento_etapa(self, nombre_etapa: str) -> Dict[str, Any]:
        """Obtener conocimiento de etapa OPTIMIZADO para tu data"""
        try:
            # Normalizar nombre de etapa
            nombre_etapa_normalizado = self._normalizar_nombre_etapa(nombre_etapa)
            
            query = """
            MATCH (etapa:EtapaProceso {nombre: $nombre_etapa})
            OPTIONAL MATCH (etapa)<-[r:APLICA_A]-(param:ParametroCalidad)
            OPTIONAL MATCH (etapa)<-[:USA_EN]-(equipo:Equipo)
            OPTIONAL MATCH (etapa)-[ant:ANTECEDE_A]->(siguiente:EtapaProceso)
            
            RETURN 
                etapa.nombre AS etapa,
                etapa.descripcion AS descripcion,
                etapa.duracion_estimada AS duracion_estimada,
                etapa.datos_requeridos AS datos_requeridos,
                etapa.buenas_practicas AS buenas_practicas,
                collect(DISTINCT {
                    parametro: param.nombre, 
                    rango: param.rango_optimo, 
                    unidad: param.unidad,
                    criticidad: r.criticidad,
                    metodo: param.metodo_medicion
                }) AS parametros,
                collect(DISTINCT {
                    equipo: equipo.nombre, 
                    estado: equipo.estado_mantenimiento,
                    id: equipo.id_equipo
                }) AS equipos,
                collect(DISTINCT {
                    siguiente_etapa: siguiente.nombre,
                    tiempo_transicion: ant.tiempo_transicion
                }) AS siguientes
            """
            resultados = self.ejecutar_consulta(query, {"nombre_etapa": nombre_etapa_normalizado})
            
            if resultados and resultados[0]:
                conocimiento = resultados[0]
                return self._limpiar_conocimiento(conocimiento)
            else:
                return self._conocimiento_por_defecto(nombre_etapa_normalizado)
                
        except Exception as e:
            print(f"⚠️ Error en Neo4j para etapa '{nombre_etapa}': {e}")
            return self._conocimiento_por_defecto(nombre_etapa)

    def consultar_mistral(self, prompt: str) -> str:
        """Consultar modelo Mistral via Ollama"""
        try:
            process = subprocess.Popen(
                ["ollama", "run", "mistral"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8"
            )
            
            stdout, stderr = process.communicate(input=prompt + "\n")
            
            if process.returncode != 0:
                print(f"Error en Ollama: {stderr}")
                return f"Error al consultar el modelo: {stderr}"
                
            return stdout.strip()
            
        except Exception as e:
            print(f"❌ Error consultando Mistral: {e}")
            return "No pude contactar al asistente de IA en este momento."
    
    def responder_pregunta_compleja(self, pregunta: str) -> str:
        """Integración completa Neo4j + Mistral como en tu informe"""
        # 1. Buscar en Neo4j
        contexto = self._obtener_contexto_neo4j(pregunta)
        
        # 2. Construir prompt
        prompt = f"""Eres un especialista en producción de tempeh del sistema UMAMI.

INFORMACIÓN DEL SISTEMA:
{contexto}

PREGUNTA: {pregunta}

RESPONDE de manera técnica y práctica:"""
        
        # 3. Consultar Mistral
        return self.consultar_mistral(prompt)
    
    def _obtener_contexto_neo4j(self, pregunta: str) -> str:
        """Obtener contexto relevante de Neo4j"""
        busqueda_limpia = re.sub(r'[^\w\s]', '', pregunta).strip().lower()
        contexto = "INFORMACIÓN RELEVANTE:\n"
        
        # Buscar desviaciones relacionadas (como en tu informe)
        query = """
        MATCH (d:Desviacion)
        WHERE toLower(d.descripcion) CONTAINS toLower($busqueda)
        RETURN d.descripcion AS descripcion, d.id_desviacion AS id,
               d.severidad AS severidad, d.clasificacion AS clasificacion
        LIMIT 3
        """
        resultados = self.ejecutar_consulta(query, {"busqueda": busqueda_limpia})
        
        if resultados:
            contexto += "DESVIACIONES ENCONTRADAS:\n"
            for r in resultados:
                contexto += f"- {r['descripcion']} (Severidad: {r['severidad']})\n"
                
                # Buscar causas
                causas = self.ejecutar_consulta("""
                MATCH (d:Desviacion {id_desviacion: $id})-[:SE_SOLUCIONA_CON]->(c:CausaPosible)
                RETURN c.descripcion AS causa
                """, {"id": r['id']})
                
                if causas:
                    contexto += "  Causas: " + ", ".join([c['causa'] for c in causas]) + "\n"
        
        return contexto if resultados else "No se encontró información específica en la base de datos."    

    def _normalizar_nombre_etapa(self, nombre_etapa: str) -> str:
        """Normalizar nombres de etapas para coincidir con la base de datos"""
        mapeo_nombres = {
            "pesado": "Pesado y limpieza",
            "limpieza": "Pesado y limpieza", 
            "remojo": "Remojo y fermentación láctica",
            "partido": "Partido y separación de cáscara",
            "cocción": "Cocción",
            "coccion": "Cocción",
            "secado": "SecadoSuperficial",
            "inoculación": "Inoculación", 
            "inoculacion": "Inoculación",
            "fermentación": "Fermentación sólida",
            "fermentacion": "Fermentación sólida",
            "congelación": "Congelación",
            "congelacion": "Congelación", 
            "envasado": "Envasado al vacío"
        }
        
        nombre_lower = nombre_etapa.lower()
        for key, valor in mapeo_nombres.items():
            if key in nombre_lower:
                return valor
        
        return nombre_etapa
    
    def _limpiar_conocimiento(self, conocimiento: Dict) -> Dict:
        """Limpiar y formatear el conocimiento"""
        # Asegurar que todos los arrays existan
        for key in ['parametros', 'equipos', 'siguientes', 'datos_requeridos', 'buenas_practicas']:
            conocimiento[key] = conocimiento.get(key) or []
        
        # Filtrar parámetros duplicados (mantener el de mayor criticidad)
        parametros_unicos = {}
        for param in conocimiento['parametros']:
            nombre = param.get('parametro')
            if nombre and nombre not in parametros_unicos:
                parametros_unicos[nombre] = param
        
        conocimiento['parametros'] = list(parametros_unicos.values())
        
        return conocimiento
    
    def _conocimiento_por_defecto(self, nombre_etapa: str) -> Dict[str, Any]:
        """Conocimiento por defecto basado en tu data real"""
        conocimientos_base = {
            "Pesado y limpieza": {
                'descripcion': 'Limpieza seca desechando granos defectuosos',
                'duracion_estimada': '45 min',
                'datos_requeridos': ['granos_descartados_kg', 'observaciones_calidad'],
                'buenas_practicas': [
                    'Usar mesa de limpieza con iluminación adecuada',
                    'Separar granos por categorías: perfectos, leves defectos, descartes',
                    'Registrar porcentaje de descarte'
                ],
                'parametros': [
                    {'parametro': 'Tiempo_Remojo', 'rango': '12-18', 'unidad': 'horas', 'criticidad': 'baja'},
                    {'parametro': 'pH_Remojo', 'rango': '4.5-5.0', 'unidad': 'pH', 'criticidad': 'media'}
                ]
            },
            "Remojo y fermentación láctica": {
                'descripcion': 'Hidratación y disminución de pH por fermentación láctica',
                'duracion_estimada': '12-18 horas',
                'datos_requeridos': ['tiempo_remojo_horas', 'ph_final', 'temperatura_ambiente'],
                'buenas_practicas': [
                    'Controlar pH inicial y final',
                    'Registrar tiempo exacto de remojo',
                    'Mantener temperatura ambiente estable'
                ],
                'parametros': [
                    {'parametro': 'pH_Remojo', 'rango': '4.5-5.0', 'unidad': 'pH', 'criticidad': 'critica'},
                    {'parametro': 'Tiempo_Remojo', 'rango': '12-18', 'unidad': 'horas', 'criticidad': 'alta'}
                ]
            },
            "Partido y separación de cáscara": {
                'descripcion': 'Partido de granos y separación de cáscara',
                'duracion_estimada': '60 min',
                'datos_requeridos': ['eficiencia_separacion_cascara', 'observaciones'],
                'parametros': [
                    {'parametro': 'Separacion_Cascara', 'rango': 'Completa', 'unidad': 'cualitativo', 'criticidad': 'alta'}
                ]
            },
            "Cocción": {
                'descripcion': 'Cocción para inhibir anti-nutrientes',
                'duracion_estimada': '60 min',
                'datos_requeridos': ['tiempo_coccion_min', 'ph_post_coccion', 'temperatura_coccion'],
                'buenas_practicas': [
                    'Controlar tiempo exacto de cocción (60 min)',
                    'Medir pH antes y después de la cocción',
                    'Mantener ebullición constante'
                ],
                'parametros': [
                    {'parametro': 'pH_PostCoccion', 'rango': '4.5-5.0', 'unidad': 'pH', 'criticidad': 'alta'}
                ]
            },
            "SecadoSuperficial": {
                'descripcion': 'Secado superficial del grano partido',
                'duracion_estimada': '30 min',
                'datos_requeridos': ['humedad_superficial', 'temperatura_secado', 'tiempo_secado_min'],
                'parametros': [
                    {'parametro': 'Humedad_Superficial', 'rango': 'Seco al tacto', 'unidad': 'cualitativo', 'criticidad': 'media'}
                ]
            },
            "Inoculación": {
                'descripcion': 'Inoculación con Rhizopus oligosporus',
                'duracion_estimada': '15 min',
                'datos_requeridos': ['cantidad_iniciador_g', 'homogeneidad_mezcla'],
                'buenas_practicas': [
                    'Verificar homogeneidad de la mezcla',
                    'Controlar cantidad exacta de iniciador',
                    'Asegurar temperatura adecuada del grano'
                ],
                'parametros': [
                    {'parametro': 'Cantidad_Iniciador', 'rango': '5-10', 'unidad': 'g/kg_soja', 'criticidad': 'alta'}
                ]
            },
            "Fermentación sólida": {
                'descripcion': 'Fermentación sólida controlada',
                'duracion_estimada': '48 horas',
                'datos_requeridos': ['temperatura_fermentacion', 'humedad_ambiente', 'tiempo_transcurrido_horas'],
                'buenas_practicas': [
                    'Monitorear temperatura cada 4 horas',
                    'Registrar humedad ambiental',
                    'Verificar formación de micelio blanco uniforme'
                ],
                'parametros': [
                    {'parametro': 'Temperatura_Fermentacion', 'rango': '27-30', 'unidad': '°C', 'criticidad': 'critica'},
                    {'parametro': 'Textura_Tempeh', 'rango': 'Compacta y firme', 'unidad': 'tacto', 'criticidad': 'media'},
                    {'parametro': 'Color_Tempeh', 'rango': 'Blanco a gris claro uniforme', 'unidad': 'visual', 'criticidad': 'media'}
                ]
            },
            "Congelación": {
                'descripcion': 'Congelación para cortar fermentación',
                'duracion_estimada': '2 horas',
                'datos_requeridos': ['temperatura_congelacion', 'tiempo_congelacion_horas', 'observaciones_textura'],
                'parametros': [
                    {'parametro': 'Temperatura_Congelacion', 'rango': '-18 o menor', 'unidad': '°C', 'criticidad': 'alta'}
                ]
            },
            "Envasado al vacío": {
                'descripcion': 'Envasado al vacío del tempeh',
                'duracion_estimada': '45 min',
                'datos_requeridos': ['presion_vacio', 'integridad_sellado', 'etiquetado_correcto'],
                'buenas_practicas': [
                    'Verificar sellado al vacío (sin fugas)',
                    'Etiquetar con lote, fecha y hora',
                    'Controlar temperatura de congelación (-18°C o menor)'
                ],
                'parametros': [
                    {'parametro': 'Aroma_Tempeh', 'rango': 'A nuez, fresco, ligeramente amoniacal', 'unidad': 'olfativo', 'criticidad': 'baja'},
                    {'parametro': 'Sabor_Tempeh', 'rango': 'A nuez, ligeramente terroso, no amargo', 'unidad': 'gustativo', 'criticidad': 'media'}
                ]
            }
        }
        
        return conocimientos_base.get(nombre_etapa, {
            'etapa': nombre_etapa,
            'descripcion': f'Procedimiento estándar para {nombre_etapa}',
            'duracion_estimada': 'Por definir',
            'parametros': [],
            'equipos': [],
            'datos_requeridos': [],
            'buenas_practicas': ['Seguir protocolos establecidos', 'Registrar todos los datos']
        })
    
    def obtener_solucion_problema(self, problema: str) -> List[Dict]:
        """Obtener soluciones para problemas - OPTIMIZADO"""
        try:
            query = """
            MATCH (param:ParametroCalidad)
            WHERE toLower(param.nombre) CONTAINS toLower($problema) 
               OR toLower(param.descripcion) CONTAINS toLower($problema)
               OR EXISTS {
                 MATCH (param)<-[:APLICA_A]-(:EtapaProceso)
                 WHERE toLower(param.nombre) CONTAINS toLower($problema)
               }
            
            OPTIONAL MATCH (param)-[:PUEDE_FALLAR_POR]->(causa:CausaPosible)
            OPTIONAL MATCH (causa)-[:SE_SOLUCIONA_CON]->(solucion:AccionCorrectiva)
            OPTIONAL MATCH (param)-[:SOLUCION_INMEDIATA]->(solucion_inmediata:AccionCorrectiva)
            
            RETURN 
                param.nombre AS parametro,
                param.rango_optimo AS rango_optimo,
                param.unidad AS unidad,
                collect(DISTINCT causa.descripcion) AS causas_posibles,
                collect(DISTINCT solucion.descripcion) AS soluciones,
                collect(DISTINCT solucion_inmediata.descripcion) AS soluciones_inmediatas
            """
            resultados = self.ejecutar_consulta(query, {"problema": problema})
            
            # Filtrar resultados vacíos
            return [r for r in resultados if any([
                r.get('causas_posibles'), 
                r.get('soluciones'), 
                r.get('soluciones_inmediatas')
            ])]
            
        except Exception as e:
            print(f"⚠️ Error obteniendo soluciones para '{problema}': {e}")
            return []
    
    def obtener_siguiente_etapa(self, etapa_actual: str) -> Optional[str]:
        """Obtener la etapa siguiente - OPTIMIZADO"""
        try:
            etapa_normalizada = self._normalizar_nombre_etapa(etapa_actual)
            
            query = """
            MATCH (actual:EtapaProceso {nombre: $etapa_actual})-[:ANTECEDE_A]->(siguiente:EtapaProceso)
            RETURN siguiente.nombre AS siguiente_etapa
            LIMIT 1
            """
            resultados = self.ejecutar_consulta(query, {"etapa_actual": etapa_normalizada})
            return resultados[0]["siguiente_etapa"] if resultados else None
            
        except Exception as e:
            print(f"⚠️ Error obteniendo siguiente etapa para '{etapa_actual}': {e}")
            return None
    
    def obtener_etapas_con_parametros(self) -> List[Dict]:
        """Obtener todas las etapas con sus parámetros críticos"""
        try:
            query = """
            MATCH (etapa:EtapaProceso)
            OPTIONAL MATCH (etapa)<-[r:APLICA_A]-(param:ParametroCalidad)
            WHERE r.criticidad IN ['critica', 'alta']
            
            RETURN 
                etapa.nombre AS etapa,
                etapa.descripcion AS descripcion,
                collect(DISTINCT {
                    parametro: param.nombre,
                    rango: param.rango_optimo,
                    unidad: param.unidad,
                    criticidad: r.criticidad
                }) AS parametros_criticos
            """
            return self.ejecutar_consulta(query)
        except Exception as e:
            print(f"⚠️ Error obteniendo etapas con parámetros: {e}")
            return []

# Instancia global
neo4j_db = Neo4jManager()