# backend/langchain_utils.py
from db_utils import db, obtener_estado_lote_actual, avanzar_etapa_lote, crear_nuevo_lote
from neo4j_utils import neo4j_db
from typing import Dict, List, Any, Optional
import re

class ProcesadorIntenciones:
    """Procesador de intenciones usando técnicas de POP - VERSIÓN CORREGIDA"""
    
    def __init__(self):
        self.patrones_intencion = {
            "nuevo_lote": [
                r"(nuevo|llegó|iniciar|comenzar).*lote",
                r"empezar.*producción",
                r"tenemos.*soja.*nueva"
            ],
            "avanzar_etapa": [
                r"(pas[oó]|avanzar|siguiente|cambiar).*etapa",
                r"termin[oé].*(pesado|limpieza|remojo|cocción|partido|inoculación|fermentación|congelación|envasado)",
                r"list[oa].*para.*(limpieza|remojo|cocción|partido|inoculación|fermentación|congelación|envasado)",
                r"avanzar.*(a|al|a la).*",
                r"ir.*(a|al|a la).*",
                r"pasar.*(a|al|a la).*",
                r"cambiar.*(a|al|a la).*",
                r"quiero.*(remojo|partido|cocción|inoculación|fermentación|congelación|envasado)",
                r"^(remojo|partido|cocción|inoculación|fermentación|congelación|envasado)$",
                r"etapa.*(remojo|partido|cocción|inoculación|fermentación|congelación|envasado)",
                r"^(congelación|congelacion|envasado)$",  # NUEVO
                r"etapa.*(congelación|congelacion|envasado)"  # NUEVO
            ],
            "consultar_problema": [
                r"(qué|como).*hago.*(temperatura|ph|tiempo)",
                r"problema.*(alta|baja|fuera)",
                r"ayuda.*(temperatura|ph|fermentación)",
                r"no.*funciona.*(incubadora|molino|balanza)",
                r"ayuda.*(fermentación|fermentacion|proceso)",  # NUEVO
                r"problema.*general",  # NUEVO
                r"ayuda.*(fermentación|fermentacion)",
                r"tengo.*duda.*(fermentación|fermentacion)",
                r"necesito.*ayuda.*(fermentación|fermentacion)"
            ],
            "consultar_procedimiento": [
                r"cómo.*(hacer|realizar|procedimiento)",
                r"qué.*(hacer|sigue|pr[oó]ximo)",
                r"explic[oa].*(etapa|paso|proceso)",
                r"buenas.*pr[áa]cticas",
                r"procedimiento.*(fermentación|fermentacion|sólida|solida)",
                r"cómo.*ferment",
                r"explic.*ferment",
                r"procedimiento.*(inoculación|inoculacion|fermentación|fermentacion|congelación|congelacion|envasado)",  # NUEVO
                r"(inoculación|inoculacion|fermentación|fermentacion).*procedimiento",  # NUEVO
                r"parámetros.*(cocción|coccion|fermentación|fermentacion|inoculación|inoculacion)",  # NUEVO
                r"(parámetros|parametros).*etapa"  # NUEVO
            ]
        }
    
    def detectar_intencion(self, mensaje: str) -> Dict[str, Any]:
        """Detectar intención usando patrones (Few-Shot approach)"""
        mensaje = mensaje.lower()
        
        for intencion, patrones in self.patrones_intencion.items():
            for patron in patrones:
                if re.search(patron, mensaje):
                    return {
                        "intencion": intencion,
                        "detalles": self._extraer_detalles(intencion, mensaje)
                    }
        
        return {"intencion": "consulta_general", "detalles": {"mensaje": mensaje}}
    
    def _extraer_detalles(self, intencion: str, mensaje: str) -> Dict[str, Any]:
        """Extraer detalles específicos de cada intención"""
        if intencion == "nuevo_lote":
            return self._extraer_datos_nuevo_lote(mensaje)
        elif intencion == "avanzar_etapa":
            return self._extraer_etapa_destino(mensaje)
        elif intencion == "consultar_problema":
            return self._extraer_problema(mensaje)
        elif intencion == "consultar_procedimiento":
            return self._extraer_procedimiento(mensaje)
        else:
            return {"texto": mensaje}
    
    def _extraer_datos_nuevo_lote(self, mensaje: str) -> Dict[str, Any]:
        """Extraer peso y datos del nuevo lote - VERSIÓN CORREGIDA"""
        import random
        import time
        
        # Buscar peso en el mensaje
        peso_match = re.search(r'(\d+[,.]?\d*)\s*(kg|kilos|kilogramos)', mensaje)
        peso = float(peso_match.group(1).replace(',', '.')) if peso_match else 100.0
        
        # Generar código de lote ÚNICO
        timestamp = int(time.time())
        random_suffix = random.randint(1000, 9999)
        codigo_lote = f"LOTE_{timestamp}_{random_suffix}"
        
        return {"peso_soja": peso, "codigo_lote": codigo_lote}
    
    def _extraer_etapa_destino(self, mensaje: str) -> Dict[str, Any]:
        """Extraer a qué etapa quiere avanzar el usuario - VERSIÓN MEJORADA"""
        mapeo_etapas = {
            "pesado": "Pesado y limpieza", 
            "limpieza": "Pesado y limpieza",
            "remojo": "Remojo y fermentación láctica",
            "partido": "Partido y separación de cáscara", 
            "cocción": "Cocción", 
            "inoculación": "Inoculación",
            "fermentación": "Fermentación sólida",
            "congelación": "Congelación",
            "envasado": "Envasado al vacío"
        }
        
        mensaje_lower = mensaje.lower()
        
        print(f"🔧 DEBUG: Analizando mensaje: '{mensaje_lower}'")  # Para debug
        
        # Buscar coincidencia exacta
        for palabra, etapa in mapeo_etapas.items():
            if palabra in mensaje_lower:
                print(f"🔧 DEBUG: Encontrada etapa '{etapa}' para palabra '{palabra}'")
                return {"etapa_destino": etapa}
        
        print(f"🔧 DEBUG: No se encontró etapa específica")
        return {"etapa_destino": "Pesado y limpieza", "inferido": True}
    
    def _extraer_problema(self, mensaje: str) -> Dict[str, Any]:
        """Extraer detalles del problema reportado"""
        problemas = {
            "temperatura": ["temperatura", "calor", "frío", "termostato"],
            "ph": ["ph", "acidez", "basicidad"], 
            "tiempo": ["tiempo", "lento", "rápido", "demora"],
            "textura": ["textura", "consistencia", "duro", "blando"],
            "color": ["color", "blanco", "negro", "gris", "manchas"]
        }
        
        for problema, palabras in problemas.items():
            if any(palabra in mensaje.lower() for palabra in palabras):
                return {"tipo_problema": problema, "descripcion": mensaje}
        
        return {"tipo_problema": "general", "descripcion": mensaje}
    
    def _extraer_procedimiento(self, mensaje: str) -> Dict[str, Any]:
        """Extraer qué procedimiento consulta"""
        etapas = ["pesado", "limpieza", "remojo", "partido", "cocción", "inoculación", "fermentación", "congelación", "envasado"]
        
        for etapa in etapas:
            if etapa in mensaje.lower():
                return {"etapa_consulta": etapa.capitalize()}
        
        return {"etapa_consulta": "general"}

class GeneradorRespuestas:
    """Generador de respuestas usando Chain-of-Thought"""
    
    def __init__(self):
        self.procesador = ProcesadorIntenciones()
    
    def generar_respuesta(self, mensaje: str) -> str:
        """Generar respuesta usando técnicas de prompting avanzado"""
        intencion = self.procesador.detectar_intencion(mensaje)
        
        # Chain-of-Thought: Descomponer en pasos
        if intencion["intencion"] == "nuevo_lote":
            return self._procesar_nuevo_lote(intencion["detalles"])
        elif intencion["intencion"] == "avanzar_etapa":
            return self._procesar_avanzar_etapa(intencion["detalles"])
        elif intencion["intencion"] == "consultar_problema":
            return self._procesar_problema(intencion["detalles"])
        elif intencion["intencion"] == "consultar_procedimiento":
            return self._procesar_procedimiento(intencion["detalles"])
        else:
            return self._procesar_consulta_general(mensaje)
    
    def _procesar_nuevo_lote(self, detalles: Dict) -> str:
        """Procesar creación de nuevo lote"""
        peso = detalles["peso_soja"]
        codigo = detalles["codigo_lote"]
        
        # Crear lote en la base de datos
        lote_id = crear_nuevo_lote(codigo, peso)
        
        if lote_id:
            # Obtener conocimiento de la etapa inicial
            conocimiento = neo4j_db.obtener_conocimiento_etapa("Pesado")
            
            respuesta = f"🎉 **¡NUEVO LOTE CREADO!** 🎉\n\n"
            respuesta += f"**Lote:** {codigo}\n"
            respuesta += f"**Peso soja:** {peso} kg\n"
            respuesta += f"**Etapa actual:** Pesado y limpieza\n\n"
            
            if conocimiento:
                respuesta += "**📋 PROCEDIMIENTO ACTUAL:**\n"
                respuesta += f"{conocimiento.get('descripcion', '')}\n\n"
                
                if conocimiento.get('datos_requeridos'):
                    respuesta += "**📊 DATOS A REGISTRAR:**\n"
                    for dato in conocimiento['datos_requeridos']:
                        respuesta += f"• {dato}\n"
                
                if conocimiento.get('buenas_practicas'):
                    respuesta += "\n**✅ BUENAS PRÁCTICAS:**\n"
                    for practica in conocimiento['buenas_practicas']:
                        respuesta += f"• {practica}\n"
            
            return respuesta
        else:
            return "❌ Hubo un error creando el lote. Revisá los datos e intentá nuevamente."
    
    def _procesar_avanzar_etapa(self, detalles: Dict) -> str:
        """Procesar avance de etapa - VERSIÓN COMPLETA QUE SÍ AVANZA"""
        estado_actual = obtener_estado_lote_actual()
        
        print(f"🔧 DEBUG _procesar_avanzar_etapa INICIADO")
        print(f"🔧 DEBUG: Estado actual: {estado_actual}")
        
        if not estado_actual:
            return "❌ No hay un lote activo. Creá un nuevo lote primero."
        
        etapa_destino = detalles["etapa_destino"]
        lote_actual = estado_actual["Codigo_Lote"]
        etapa_actual = estado_actual["Nombre_Etapa"]
        
        print(f"🔧 DEBUG: Lote: {lote_actual}, De: {etapa_actual}, A: {etapa_destino}")
        
        # Obtener ID del lote
        lote_info = db.ejecutar_consulta(
            "SELECT ID_Lote FROM Lote_Produccion WHERE Codigo_Lote = %s", 
            (lote_actual,)
        )
        print(f"🔧 DEBUG: Info lote: {lote_info}")
        
        if not lote_info:
            return "❌ Error: Lote no encontrado"
        
        lote_id = lote_info[0]["ID_Lote"]
        
        # Obtener ID de la etapa destino
        etapa_info = db.ejecutar_consulta(
            "SELECT ID_Etapa FROM Etapa_Produccion WHERE Nombre_Etapa = %s", 
            (etapa_destino,)
        )
        print(f"🔧 DEBUG: Info etapa destino: {etapa_info}")
        
        if not etapa_info:
            return f"❌ Error: Etapa '{etapa_destino}' no encontrada"
        
        etapa_id = etapa_info[0]["ID_Etapa"]
        
        print(f"🔧 DEBUG: Lote ID: {lote_id}, Etapa ID: {etapa_id}")
        
        # Obtener conocimiento de la nueva etapa
        conocimiento = neo4j_db.obtener_conocimiento_etapa(etapa_destino)
        
        if not conocimiento:
            return f"❌ No encontré información para la etapa '{etapa_destino}'"
        
        # ✅✅✅ EJECUTAR EL AVANCE REAL ✅✅✅
        try:
            resultado = avanzar_etapa_lote(lote_id, etapa_id)
            print(f"🔧 DEBUG: Resultado de avanzar_etapa_lote: {resultado}")
            
            if not resultado:
                return f"❌ Error avanzando a {etapa_destino}. Revisá los logs."
                
        except Exception as e:
            print(f"🔧 DEBUG: Error en avanzar_etapa_lote: {e}")
            return f"❌ Error técnico avanzando etapa: {e}"
        
        # Construir respuesta
        respuesta = f"🔄 **AVANZANDO ETAPA**\n\n"
        respuesta += f"**Lote:** {lote_actual}\n"
        respuesta += f"**De:** {etapa_actual}\n"
        respuesta += f"**A:** {etapa_destino}\n\n"
        
        respuesta += f"**📋 PROCEDIMIENTO:**\n{conocimiento.get('descripcion', '')}\n\n"
        
        if conocimiento.get('parametros'):
            respuesta += "**🎯 PARÁMETROS A CONTROLAR:**\n"
            for param in conocimiento['parametros']:
                respuesta += f"• {param['parametro']}: {param['rango']} {param.get('unidad', '')}\n"
        
        if conocimiento.get('datos_requeridos'):
            respuesta += "\n**📊 DATOS A REGISTRAR:**\n"
            for dato in conocimiento['datos_requeridos']:
                respuesta += f"• {dato}\n"
        
        if conocimiento.get('buenas_practicas'):
            respuesta += "\n**✅ BUENAS PRÁCTICAS:**\n"
            for practica in conocimiento['buenas_practicas']:
                respuesta += f"• {practica}\n"
        
        respuesta += f"\n✅ **¡Etapa avanzada EXITOSAMENTE!**"
        
        print(f"🔧 DEBUG _procesar_avanzar_etapa FINALIZADO - Respuesta generada")
        return respuesta
    
    def _procesar_problema(self, detalles: Dict) -> str:
        """Procesar consulta de problema"""
        tipo_problema = detalles["tipo_problema"]
        descripcion = detalles["descripcion"]
        
        # Buscar soluciones en el grafo
        soluciones = neo4j_db.obtener_solucion_problema(tipo_problema)
        
        if not soluciones:
            return f"🤔 No encontré soluciones específicas para '{tipo_problema}'. ¿Podrías describir mejor el problema?"
        
        respuesta = f"🔧 **SOLUCIONES PARA:** {tipo_problema.upper()}\n\n"
        
        for sol in soluciones:
            if sol.get('parametro'):
                respuesta += f"**Parámetro:** {sol['parametro']} (Óptimo: {sol.get('rango_optimo', 'N/A')})\n\n"
            
            if sol.get('causas_posibles'):
                respuesta += "**🕵️ CAUSAS POSIBLES:**\n"
                for causa in sol['causas_posibles']:
                    if causa: respuesta += f"• {causa}\n"
            
            if sol.get('soluciones_inmediatas'):
                respuesta += "\n**🚀 SOLUCIONES INMEDIATAS:**\n"
                for solucion in sol['soluciones_inmediatas']:
                    if solucion: respuesta += f"• {solucion}\n"
            
            if sol.get('soluciones'):
                respuesta += "\n**📋 ACCIONES CORRECTIVAS:**\n"
                for solucion in sol['soluciones']:
                    if solucion: respuesta += f"• {solucion}\n"
        
        return respuesta
    
    def _procesar_procedimiento(self, detalles: Dict) -> str:
        """Procesar consulta de procedimiento"""
        etapa = detalles.get("etapa_consulta", "general")
        
        if etapa != "general":
            conocimiento = neo4j_db.obtener_conocimiento_etapa(etapa)
            
            if conocimiento:
                respuesta = f"📖 **PROCEDIMIENTO: {etapa.upper()}**\n\n"
                respuesta += f"{conocimiento.get('descripcion', '')}\n\n"
                
                if conocimiento.get('parametros'):
                    respuesta += "**🎯 PARÁMETROS CRÍTICOS:**\n"
                    for param in conocimiento['parametros']:
                        respuesta += f"• {param['parametro']}: {param['rango']} {param.get('unidad', '')}\n"
                
                if conocimiento.get('buenas_practicas'):
                    respuesta += "\n**✅ BUENAS PRÁCTICAS:**\n"
                    for practica in conocimiento['buenas_practicas']:
                        respuesta += f"• {practica}\n"
                
                if conocimiento.get('equipos'):
                    respuesta += "\n**🔧 EQUIPOS NECESARIOS:**\n"
                    for equipo in conocimiento['equipos']:
                        if equipo['equipo']: 
                            respuesta += f"• {equipo['equipo']} ({equipo.get('estado', 'Estado N/A')})\n"
                
                return respuesta
        
        # Respuesta general si no se especifica etapa
        return "📋 **PROCESO COMPLETO DE TEMPEH:**\n\n1. 🏷️ Pesado y limpieza\n2. 💧 Remojo y fermentación láctica\n3. 🔨 Partido y separación de cáscara\n4. 🍲 Cocción\n5. 🧫 Inoculación\n6. 🌡️ Fermentación sólida\n7. ❄️ Congelación\n8. 📦 Envasado al vacío\n\n¿De qué etapa específica necesitás información?"
    
    def _procesar_consulta_general(self, mensaje: str) -> str:
        """Procesar consultas generales"""
        estado_actual = obtener_estado_lote_actual()
        
        if estado_actual:
            lote = estado_actual["Codigo_Lote"]
            etapa = estado_actual["Nombre_Etapa"]
            return f"🤖 **ASISTENTE UMAMI**\n\nActualmente tenés el **Lote {lote}** en etapa **{etapa}**.\n\n¿En qué puedo ayudarte? Podés:\n• 🆕 Crear un nuevo lote\n• 🔄 Avanzar de etapa  \n• 🔧 Consultar sobre problemas\n• 📖 Pedir procedimientos\n• 📊 Registrar datos"
        else:
            return "🤖 **ASISTENTE UMAMI**\n\n¡Hola! Soy tu asistente para la producción de tempeh.\n\nPodés:\n• 🆕 Crear un nuevo lote\n• 📖 Consultar procedimientos\n• 🔧 Resolver problemas\n• 📊 Seguir el proceso paso a paso\n\n¿Por dónde empezamos?"

# Instancia global
generador = GeneradorRespuestas()