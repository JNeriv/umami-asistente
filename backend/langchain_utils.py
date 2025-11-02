# backend/langchain_utils.py
from db_utils import (
    db, 
    obtener_estado_lote_actual, 
    avanzar_etapa_lote, 
    crear_nuevo_lote, 
    obtener_todos_lotes,
    obtener_lote_por_codigo,
    obtener_siguiente_etapa,
    obtener_parametros_etapa_completo,
    crear_solicitudes_datos,
    registrar_dato_lote,
    verificar_datos_pendientes,
    marcar_datos_completados,
    obtener_proximo_parametro_pendiente,
    esta_esperando_datos,
    puede_avanzar_etapa,
    obtener_parametros_etapa_mejorado
)
from neo4j_utils import neo4j_db
from typing import Dict, List, Any, Optional
import re
from nlp_utils import clasificador_nlp

class ProcesadorIntenciones:
    """Procesador de intenciones MEJORADO"""
    
    def __init__(self):
        self.patrones_intencion = {
            "nuevo_lote": [
                r"(crear|nuevo|iniciar|empezar).*lote",
                r"lote.*nuevo",
                r"empezar.*produccion",
                r"tenemos.*soja"
            ],
            "avanzar_etapa": [
                r"(avanzar|pasar|siguiente|cambiar|continuar).*etapa",
                r"etapa.*(siguiente|avanzar|proxima)",
                r"termin[oó].*(pesado|limpieza|remojo|cocción|partido|inoculación|fermentación|congelación|envasado)",
                r"list[oa].*para.*(limpieza|remojo|cocción|partido|inoculación|fermentación|congelación|envasado)",
                r"^(remojo|partido|cocción|inoculación|fermentación|congelación|envasado)$",
                r"quiero.*(remojo|partido|cocción|inoculación|fermentación|congelación|envasado)",
                r"lote.*\d+.*avanzar",
                r"lote.*\d+.*siguiente", 
                r"^\w+\d+.*avanzar",
                r"^\w+\d+.*siguiente",
                r"avanzar.*lote.*\d+",
                r"siguiente.*lote.*\d+"
            ],
            "consultar_problema": [
                r"(problema|error|falla|incidente|dificultad)",
                r"(no funciona|no anda|est[aá] mal)", 
                r"(temperatura|ph|tiempo).*(alto|bajo|fuera|mal)",
                r"ayuda.*(temperatura|ph|fermentación|proceso)",
                r"qu[eé].*hacer.*(problema|error)",
                r"tengo.*problema", 
                r"necesito.*ayuda",
                r".*demasiado.*(alto|bajo)",  # 🆕 NUEVO: "demasiado alto/bajo"
                r".*fuera de rango",  # 🆕 NUEVO: "fuera de rango"
                r"^(temperatura|ph).*(alta|bajo|alto|baja)",  # 🆕 NUEVO: "temperatura alta"
                r".*fermentación.*(alta|baja)"  # 🆕 NUEVO: "fermentación alta"
            ],
            "consultar_procedimiento": [
                r"(c[oó]mo|procedimiento|paso a paso|instrucciones)",
                r"(qu[eé]|qu[eé] hacer).*sigue",
                r"explic[aá].*(etapa|paso|proceso)",
                r"buenas.*pr[aá]cticas",
                r"par[aá]metros.*etapa",
                r"^procedimiento\s+\w+$",
                r"^c[oó]mo.*\w+$",
                r"instrucciones.*\w+" 
            ],
            "saludo": [
                r"hola|buenos|buenas|hey|hi",
                r"qu[eé] tal|c[oó]mo est[aá]"
            ],
            "despedida": [
                r"chau|adios|bye|nos vemos|hasta luego",
                r"gracias|thank you"
            ],
            "registrar_dato": [
                r"^(registrar|ingresar|cargar|anotar)\s+",  
                r"^\d+[,.]?\d*\s*(ph|°c|horas|minutos|kg|g|unidades)$",
                r"^(ph|temperatura|tiempo|cantidad|iniciador)\s+\d+"
            ],
            "consultar_etapa_especifica": [
                r"^(pesado|limpieza|remojo|partido|separaci[oó]n|cascara|cocci[oó]n|inoculaci[oó]n|fermentaci[oó]n|congelaci[oó]n|envasado)$",
                r"^(pesado y limpieza|remojo y fermentaci[oó]n|l[áa]ctica|partido y separaci[oó]n|cocci[oó]n|inoculaci[oó]n|fermentaci[oó]n s[oó]lida|congelaci[oó]n|envasado al vac[ií]o)$"
            ]
        }
    
    def detectar_intencion(self, mensaje: str) -> Dict[str, Any]:
        """Detectar intención con mejor precisión"""
        mensaje = mensaje.lower().strip()
        
        # Detección exacta primero
        if not mensaje or mensaje in ["hola", "hi", "hey"]:
            return {"intencion": "saludo", "detalles": {"tipo": "simple"}}
        
        for intencion, patrones in self.patrones_intencion.items():
            for patron in patrones:
                if re.search(patron, mensaje):
                    print(f"🎯 Intención detectada: {intencion} para '{mensaje}'")
                    return {
                        "intencion": intencion,
                        "detalles": self._extraer_detalles(intencion, mensaje)
                    }
        
        return {"intencion": "consulta_general", "detalles": {"mensaje": mensaje}}
    
    def _extraer_detalles(self, intencion: str, mensaje: str) -> Dict[str, Any]:
        """Extraer detalles MEJORADO con lotes específicos"""
        if intencion == "nuevo_lote":
            return self._extraer_datos_nuevo_lote(mensaje)
        elif intencion == "avanzar_etapa":
            return self._extraer_etapa_destino(mensaje)
        elif intencion == "consultar_problema":
            return self._extraer_problema(mensaje)
        elif intencion == "consultar_procedimiento":
            return self._extraer_procedimiento(mensaje)
        elif intencion == "saludo":
            return {"tipo": "complejo" if len(mensaje.split()) > 2 else "simple"}
        else:
            return {"texto": mensaje}
    
    def _extraer_datos_nuevo_lote(self, mensaje: str) -> Dict[str, Any]:
        """Extraer peso y datos del nuevo lote"""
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
        """Extraer etapa destino Y lote específico - VERSIÓN MÁS ROBUSTA"""
        mapeo_etapas = {
            "pesado": 1, "limpieza": 1, "remojo": 2, "partido": 3, 
            "cocción": 4, "coccion": 4, "secado": 5, "inoculación": 6, 
            "inoculacion": 6, "fermentación": 7, "fermentacion": 7, 
            "congelación": 8, "congelacion": 8, "envasado": 9
        }
        
        mapeo_nombres = {
            1: "Pesado y limpieza", 2: "Remojo y fermentación láctica", 
            3: "Partido y separación de cáscara", 4: "Cocción",
            5: "SecadoSuperficial", 6: "Inoculación", 7: "Fermentación sólida",
            8: "Congelación", 9: "Envasado al vacío"
        }
        
        mensaje_lower = mensaje.lower()
        
        # 🎯 DETECCIÓN SUPER MEJORADA DE LOTES
        lote_especifico = None
        
        # 1. Primero buscar patrones específicos con "lote"
        patron_lote_explicito = r'(?:^|\s)(?:lote|lot)[\s]*([a-zA-Z0-9]+)(?:\s|$)'
        match_explicito = re.search(patron_lote_explicito, mensaje, re.IGNORECASE)
        if match_explicito:
            lote_candidato = match_explicito.group(1).strip()
            if lote_candidato and len(lote_candidato) >= 1:
                lote_especifico = f"LOTE{lote_candidato}" if lote_candidato.isdigit() else lote_candidato.upper()
                print(f"🔍 Lote detectado (explícito): '{lote_especifico}'")
        
        # 2. Si no encontró, buscar cualquier código que empiece con "lote"
        if not lote_especifico:
            patron_lote_inline = r'(?:^|\s)(lote[a-zA-Z0-9]+)(?:\s|$)'
            match_inline = re.search(patron_lote_inline, mensaje, re.IGNORECASE)
            if match_inline:
                lote_especifico = match_inline.group(1).upper()
                print(f"🔍 Lote detectado (inline): '{lote_especifico}'")
        
        # 3. Si todavía no, buscar números solos que podrían ser códigos
        if not lote_especifico:
            patron_numeros = r'(?:^|\s)(\d{2,})(?:\s|$)'
            match_numeros = re.search(patron_numeros, mensaje)
            if match_numeros:
                numero = match_numeros.group(1)
                lote_especifico = f"LOTE{numero}"
                print(f"🔍 Lote detectado (números): '{lote_especifico}'")
        
        # 4. Finalmente, buscar cualquier palabra que contenga números
        if not lote_especifico:
            palabras = mensaje.split()
            for palabra in palabras:
                palabra_clean = palabra.strip().upper()
                # Si tiene números y no es una palabra común de acción
                if (any(c.isdigit() for c in palabra_clean) and 
                    len(palabra_clean) >= 2 and
                    palabra_clean.lower() not in ["avanzar", "etapa", "siguiente", "proxima"]):
                    
                    lote_especifico = palabra_clean
                    # Si es solo números, agregar prefijo LOTE
                    if palabra_clean.isdigit():
                        lote_especifico = f"LOTE{palabra_clean}"
                    print(f"🔍 Lote inferido: '{lote_especifico}'")
                    break
        
        # Buscar etapa destino
        etapa_id = None
        etapa_nombre_destino = None
        
        for palabra, id_etapa in mapeo_etapas.items():
            if palabra in mensaje_lower:
                etapa_id = id_etapa
                etapa_nombre_destino = mapeo_nombres[id_etapa]
                break
        
        # Si hay palabras de acción pero no etapa específica, es "siguiente"
        if not etapa_id and any(palabra in mensaje_lower for palabra in 
                            ["siguiente", "avanzar", "proxima", "next", "continuar", "pasar"]):
            etapa_id = "siguiente"
            etapa_nombre_destino = "siguiente"
        
        return {
            "etapa_destino": etapa_nombre_destino,
            "etapa_id": etapa_id,
            "lote_especifico": lote_especifico,
            "accion": "avanzar" if not etapa_nombre_destino or etapa_nombre_destino == "siguiente" else "ir_a"
        }
    
    def _extraer_problema(self, mensaje: str) -> Dict[str, Any]:
        """Extraer detalles del problema MEJORADO"""
        problemas = {
            "temperatura": ["temperatura", "calor", "fr[ií]o", "termostato", "calefaccion", "ventilacion"],
            "ph": ["ph", "acidez", "basicidad", "[aá]cido", "alcalino"], 
            "tiempo": ["tiempo", "lento", "r[aá]pido", "demora", "duraci[oó]n"],
            "textura": ["textura", "consistencia", "duro", "blando", "compacto"],
            "color": ["color", "blanco", "negro", "gris", "manchas", "oscuro"],
            "olor": ["olor", "huele", "aroma", "mal olor", "fragancia"],
            "fermentacion": ["fermentaci[oó]n", "hongo", "micelio", "rhizopus", "oligosporus"]
        }
        
        mensaje_lower = mensaje.lower()
        
        for problema, palabras in problemas.items():
            if any(re.search(palabra, mensaje_lower) for palabra in palabras):
                return {
                    "tipo_problema": problema, 
                    "descripcion": mensaje,
                    "urgencia": "alta" if problema in ["temperatura", "ph", "olor"] else "media"
                }
        
        return {"tipo_problema": "general", "descripcion": mensaje, "urgencia": "baja"}
    
    def _extraer_procedimiento(self, mensaje: str) -> Dict[str, Any]:
        """Extraer qué procedimiento consulta"""
        etapas = {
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
        
        for etapa_key, etapa_nombre in etapas.items():
            if etapa_key in mensaje_lower:
                return {"etapa_consulta": etapa_nombre, "etapa_key": etapa_key}
        
        return {"etapa_consulta": "general"}

    def detectar_intencion_con_contexto(self, mensaje: str, contexto_anterior: Dict = None) -> Dict[str, Any]:
        """Detectar intención considerando el contexto previo"""
        mensaje = mensaje.lower().strip()
        
        # 🎯 DETECCIÓN DE RESPUESTA A PARÁMETRO PENDIENTE
        if contexto_anterior and contexto_anterior.get('esperando_dato'):
            # Si estábamos esperando un dato, tratar como registro
            return {
                "intencion": "registrar_dato",
                "detalles": {
                    "texto": mensaje,
                    "contexto_previo": contexto_anterior
                }
            }
        
        # Resto de la detección normal...
        return self.detectar_intencion(mensaje)

class GeneradorRespuestas:
    """Generador de respuestas MEJORADO con manejo de múltiples lotes"""
    
    def __init__(self):
        self.procesador = ProcesadorIntenciones()
        self.contexto_conversacion = {}
        self.contexto_activo_por_lote = {}  # {id_lote: contexto}
    
    def _extraer_valor_numerico(self, mensaje: str) -> Optional[float]:
        """Extraer valor numérico de forma robusta"""
        try:
            # Limpiar el mensaje
            mensaje_limpio = mensaje.replace(',', '.').strip()
            
            # Buscar patrones numéricos
            patrones = [
                r'^(\d+[.,]?\d*)$',  # Solo número: 5, 5.6, 5,6
                r'(\d+[.,]?\d*)',    # Número dentro de texto
            ]
            
            for patron in patrones:
                match = re.search(patron, mensaje_limpio)
                if match:
                    valor_str = match.group(1).replace(',', '.')
                    # 🆕 CORREGIR: Preservar el signo negativo
                    return float(valor_str)
            
            # Si no encuentra con patrones, intentar conversión directa
            if mensaje_limpio.replace('.', '').replace('-', '').isdigit():
                return float(mensaje_limpio)
                
            return None
        except (ValueError, AttributeError):
            return None

    def generar_respuesta(self, mensaje: str) -> str:
        """Generar respuesta MEJORADA con contexto"""
        coincidencia_lote = re.search(r"lote\s*(\d+)", mensaje.lower())
        if coincidencia_lote:
            id_lote = f"LOTE{int(coincidencia_lote.group(1)):03d}"
            self.contexto_conversacion['id_lote'] = id_lote
            print(f"📦 Contexto actualizado -> {id_lote}")
        
        # 🆕 PRIMERO VERIFICAR SI ESTAMOS ESPERANDO UN DATO
        if self.contexto_conversacion.get('esperando_dato'):
            intencion = {
                "intencion": "registrar_dato",
                "detalles": {"texto": mensaje}
            }
            # 🚨 NO LIMPIAR EL CONTEXTO AQUÍ - lo hará _procesar_registro_dato
            print("🎯 DETECTADO: Respuesta a parámetro pendiente")
        else:
            # Detección normal
            intencion = self.procesador.detectar_intencion(mensaje)
        
        print(f"🧠 Procesando: '{mensaje}' -> {intencion['intencion']}")
        
        # Manejar diferentes intenciones
        if intencion["intencion"] == "saludo":
            return self._procesar_saludo(intencion["detalles"])
        elif intencion["intencion"] == "nuevo_lote":
            # 🆕 LIMPIAR CONTEXTO AL CREAR NUEVO LOTE
            self.contexto_conversacion = {}
            return self._procesar_nuevo_lote(intencion["detalles"])
        elif intencion["intencion"] == "avanzar_etapa":
            return self._procesar_avanzar_etapa(intencion["detalles"])
        elif intencion["intencion"] == "consultar_etapa_especifica":
            return self._procesar_etapa_especifica(intencion["detalles"])
        elif intencion["intencion"] == "consultar_problema":
            return self._procesar_problema(intencion["detalles"])
        elif intencion["intencion"] == "consultar_procedimiento":
            return self._procesar_procedimiento(intencion["detalles"])
        elif intencion["intencion"] == "registrar_dato": 
            return self._procesar_registro_dato(intencion["detalles"])
        elif intencion["intencion"] == "despedida":
            # 🆕 LIMPIAR CONTEXTO AL DESPEDIRSE
            self.contexto_conversacion = {}
            return self._procesar_despedida()
        else:
            # 🆕 SI HAY CONTEXTO PENDIENTE PERO EL USUARIO HACE OTRA COSA
            if self.contexto_conversacion.get('esperando_dato'):
                parametro_pendiente = self.contexto_conversacion.get('parametro_actual')
                return f"📝 **Todavía necesito que registres:** {parametro_pendiente}\n\n💡 **Por favor, ingresá el valor numérico:**"
            
            return self._procesar_consulta_general(mensaje)
            
    def _procesar_saludo(self, detalles: Dict) -> str:
        """Procesar saludos de forma más natural"""
        if detalles.get("tipo") == "simple":
            return "¡Hola! 👋 Soy tu asistente UMAMI para la producción de tempeh. ¿En qué puedo ayudarte hoy?"
        else:
            estado_actual = obtener_estado_lote_actual()
            if estado_actual:
                return f"¡Hola! 👋 Veo que tenés el **Lote {estado_actual['Codigo_Lote']}** en **{estado_actual['Nombre_Etapa']}**. ¿Necesitás ayuda con algo específico?"
            else:
                return "¡Hola! 👋 No hay lotes activos en este momento. ¿Querés crear uno nuevo o necesitás ayuda con otra cosa?"
    
    def _procesar_problema(self, detalles: Dict) -> str:
        """Procesar consulta de problema - CON NLP INTEGRADO"""
        descripcion = detalles["descripcion"]
        tipo_problema = detalles.get("tipo_problema", "general")
        urgencia = detalles.get("urgencia", "media")
        
        print(f"🔍 Procesando problema: '{descripcion}' (tipo: {tipo_problema}, urgencia: {urgencia})")
        
        # 🆕 CLASIFICACIÓN NLP AUTOMÁTICA
        try:
            from nlp_utils import clasificador_nlp
            clasificacion = clasificador_nlp.clasificar_problema(descripcion)
            
            print(f"🎯 NLP: '{descripcion}' -> {clasificacion['clasificacion']} "
                f"(confianza: {clasificacion['confianza']:.2f})")
            
            # Obtener recomendaciones automáticas
            recomendaciones = clasificador_nlp.obtener_recomendaciones(
                clasificacion["clasificacion"], 
                tipo_problema
            )
            
        except Exception as e:
            print(f"⚠️ NLP no disponible: {e}")
            # Fallback si NLP no está disponible
            clasificacion = {
                "clasificacion": "Alerta", 
                "confianza": 0.7,
                "probabilidades": {"Alerta": 0.7, "Crítico": 0.2, "Normal": 0.1}
            }
            recomendaciones = [
                "🔍 Verificar parámetros del proceso",
                "📊 Revisar equipos involucrados", 
                "📝 Documentar observaciones"
            ]
        
        # Obtener soluciones de Neo4j
        soluciones_neo4j = []
        try:
            soluciones_neo4j = neo4j_db.obtener_solucion_problema(tipo_problema)
            print(f"🔧 Soluciones Neo4j encontradas: {len(soluciones_neo4j)}")
        except Exception as e:
            print(f"⚠️ Error obteniendo soluciones Neo4j: {e}")
        
        # 🎯 CONSTRUIR RESPUESTA SEGÚN CLASIFICACIÓN
        if clasificacion["clasificacion"] == "Crítico":
            respuesta = f"🚨 **PROBLEMA CRÍTICO DETECTADO** 🚨\n\n"
            respuesta += f"**Descripción:** {descripcion}\n"
            respuesta += f"**Confianza del análisis:** {clasificacion['confianza']:.0%}\n\n"
            
        elif clasificacion["clasificacion"] == "Alerta":
            respuesta = f"⚠️ **ALERTA DETECTADA** ⚠️\n\n"
            respuesta += f"**Descripción:** {descripcion}\n" 
            respuesta += f"**Confianza del análisis:** {clasificacion['confianza']:.0%}\n\n"
            
        else:  # Normal
            respuesta = f"✅ **SITUACIÓN NORMAL** ✅\n\n"
            respuesta += f"**Descripción:** {descripcion}\n\n"
        
        # 🆕 AGREGAR RECOMENDACIONES AUTOMÁTICAS
        respuesta += "**📋 ACCIONES RECOMENDADAS:**\n"
        for i, rec in enumerate(recomendaciones[:4], 1):  # Máximo 4 recomendaciones
            respuesta += f"{i}. {rec}\n"
        
        # 🔧 AGREGAR SOLUCIONES ESPECÍFICAS DE NEO4J
        if soluciones_neo4j and clasificacion["clasificacion"] != "Normal":
            respuesta += f"\n**🔧 SOLUCIONES ESPECÍFICAS ({tipo_problema}):**\n"
            for i, sol in enumerate(soluciones_neo4j[:3], 1):  # Máximo 3 soluciones
                if sol.get('soluciones'):
                    sol_texto = sol['soluciones'][0] if isinstance(sol['soluciones'], list) else sol['soluciones']
                    respuesta += f"{i}. {sol_texto}\n"
                elif sol.get('soluciones_inmediatas'):
                    sol_texto = sol['soluciones_inmediatas'][0] if isinstance(sol['soluciones_inmediatas'], list) else sol['soluciones_inmediatas']
                    respuesta += f"{i}. {sol_texto}\n"
        
        # 📊 AGREGAR INFORMACIÓN DE CLASIFICACIÓN
        # 📊 AGREGAR INFORMACIÓN DE CLASIFICACIÓN CON EXPLICACIÓN
        respuesta += f"\n**🔍 ANÁLISIS AUTOMÁTICO:** {clasificacion['clasificacion']}"
        respuesta += f" | **Confianza:** {clasificacion['confianza']:.0%}"

        # 🆕 EXPLICAR QUÉ SIGNIFICA LA CONFIANZA
        if clasificacion['confianza'] < 0.6:
            respuesta += f"\n   ⚠️ *Confianza baja - El modelo no está muy seguro*"
        elif clasificacion['confianza'] < 0.8:
            respuesta += f"\n   ✅ *Confianza media - Análisis probablemente correcto*"
        else:
            respuesta += f"\n   🎯 *Confianza alta - Análisis muy confiable*"
        
        # 🎯 SUGERIR PRÓXIMOS PASOS SEGÚN CRITICIDAD
        if clasificacion["clasificacion"] == "Crítico":
            respuesta += "\n\n**🆘 PRÓXIMOS PASOS CRÍTICOS:**"
            respuesta += "\n1. 🛑 Detener proceso inmediatamente"
            respuesta += "\n2. 📦 Aislar lote afectado" 
            respuesta += "\n3. 📞 Notificar al supervisor"
            respuesta += "\n4. 📋 Documentar incidente completo"
        
        elif clasificacion["clasificacion"] == "Alerta":
            respuesta += "\n\n**📈 PRÓXIMOS PASOS:**"
            respuesta += "\n1. 👀 Incrementar monitoreo"
            respuesta += "\n2. ⚙️ Ajustar parámetros"
            respuesta += "\n3. 📝 Registrar observaciones"
            respuesta += "\n4. 🕐 Revisar en próximas 24h"
        
        # 💡 AGREGAR CONSEJO FINAL
        respuesta += f"\n\n💡 **Tip:** Podés consultar 'procedimiento {tipo_problema}' para más detalles"
        
        return respuesta
    
    def _procesar_nuevo_lote(self, detalles: Dict) -> str:
        """Procesar creación de nuevo lote - VERSIÓN DEFINITIVAMENTE CORREGIDA"""
        peso = detalles["peso_soja"]
        
        try:
            print(f"🔧 Creando nuevo lote con {peso}kg")
            
            # 🎯 LLAMADA CORRECTA con parámetro nombrado
            lote_id = crear_nuevo_lote(peso_soja=peso)
            
            if lote_id:
                # Obtener el código real del lote creado
                lote_info = db.ejecutar_consulta(
                    "SELECT Codigo_Lote FROM Lote_Produccion WHERE ID_Lote = %s", 
                    (lote_id,)
                )
                
                if lote_info:
                    codigo_real = lote_info[0]["Codigo_Lote"]
                else:
                    codigo_real = f"LOTE_{lote_id}"  # Fallback
                
                conocimiento = neo4j_db.obtener_conocimiento_etapa("Pesado y limpieza")
                
                respuesta = f"🎉 **¡NUEVO LOTE CREADO!** 🎉\n\n"
                respuesta += f"**Lote:** {codigo_real}\n"
                respuesta += f"**Peso soja:** {peso} kg\n"
                respuesta += f"**Etapa actual:** Pesado y limpieza\n\n"
                
                if conocimiento and conocimiento.get('descripcion'):
                    respuesta += f"**📋 PROCEDIMIENTO ACTUAL:**\n{conocimiento['descripcion']}\n\n"
                
                if conocimiento and conocimiento.get('buenas_practicas'):
                    respuesta += "**✅ BUENAS PRÁCTICAS:**\n"
                    for practica in conocimiento['buenas_practicas'][:3]:
                        respuesta += f"• {practica}\n"
                
                respuesta += f"\n💡 **Siguiente paso:** Cuando termines, decime 'avanzar etapa'"
                
                return respuesta
            else:
                return "❌ Hubo un error creando el lote. Revisá los datos e intentá nuevamente."
                
        except Exception as e:
            print(f"❌ ERROR en _procesar_nuevo_lote: {e}")
            return f"❌ Error técnico creando el lote: {str(e)}"
    
    def _procesar_etapa_especifica(self, detalles: Dict) -> str:
        """Procesar cuando el usuario menciona directamente una etapa"""
        etapa_consulta = detalles.get("texto", "").strip()
        
        # Normalizar el nombre de la etapa
        mapeo_etapas = {
            "pesado": "Pesado y limpieza",
            "limpieza": "Pesado y limpieza",
            "remojo": "Remojo y fermentación láctica", 
            "partido": "Partido y separación de cáscara",
            "separacion": "Partido y separación de cáscara",
            "cascara": "Partido y separación de cáscara",
            "coccion": "Cocción",
            "inoculacion": "Inoculación",
            "fermentacion": "Fermentación sólida", 
            "congelacion": "Congelación",
            "envasado": "Envasado al vacío"
        }
        
        etapa_normalizada = mapeo_etapas.get(etapa_consulta.lower(), etapa_consulta)
        return self._procesar_procedimiento({"etapa_consulta": etapa_normalizada, "etapa_key": etapa_consulta.lower()})

    def _procesar_avanzar_etapa(self, detalles: Dict) -> str:
        """Procesar avance de etapa - VERSIÓN CON DATOS OBLIGATORIOS"""
        try:
            lote_especifico = detalles.get("lote_especifico")
            etapa_destino = detalles.get("etapa_destino")
            etapa_id = detalles.get("etapa_id")
            accion = detalles.get("accion", "avanzar")
            
            print(f"🔧 DEBUG _procesar_avanzar_etapa: lote_especifico={lote_especifico}")
            
            # 🎯 DETERMINAR QUÉ LOTE USAR
            lote_info = None
            
            if lote_especifico:
                print(f"🔍 Buscando lote específico: {lote_especifico}")
                lote_info = obtener_lote_por_codigo(lote_especifico)
                if not lote_info:
                    # Si no encuentra exacto, intentar con diferentes formatos
                    posibles_formatos = [
                        lote_especifico,
                        f"LOTE{lote_especifico}" if lote_especifico.isdigit() else lote_especifico,
                        lote_especifico.replace("LOTE", "").replace("lote", ""),
                        f"LOTE_{lote_especifico}"
                    ]
                    
                    for formato in posibles_formatos:
                        if formato != lote_especifico:  # No repetir la búsqueda original
                            print(f"🔍 Intentando formato alternativo: {formato}")
                            lote_info = obtener_lote_por_codigo(formato)
                            if lote_info:
                                break
                    
                    if not lote_info:
                        # Listar lotes disponibles para ayudar al usuario
                        lotes_disponibles = self._obtener_lotes_disponibles_str()
                        
                        respuesta_error = f"❌ No encontré el lote '{lote_especifico}'. "
                        respuesta_error += f"\n\n📋 **Lotes disponibles:**\n{lotes_disponibles}"
                        respuesta_error += f"\n\n💡 **Tip:** Podés usar:\n• `avanzar etapa` (lote activo)\n• `LOTE001 avanzar`\n• `lote001 avanzar`"
                        
                        return respuesta_error
            else:
                # Usar lote activo por defecto (el más reciente)
                lote_info = obtener_estado_lote_actual()
                if not lote_info:
                    return "❌ No hay un lote activo. Creá un nuevo lote primero."
            
            # 🎯 VERIFICAR QUE TENEMOS TODOS LOS DATOS DEL LOTE
            if not lote_info.get('ID_Etapa_Actual'):
                print(f"⚠️  Lote {lote_info['Codigo_Lote']} no tiene etapa actual, buscando...")
                # Buscar la etapa actual en Estado_Lote
                etapa_actual = db.ejecutar_consulta("""
                    SELECT ep.ID_Etapa, ep.Nombre_Etapa 
                    FROM Estado_Lote el
                    JOIN Etapa_Produccion ep ON el.ID_Etapa_Actual = ep.ID_Etapa
                    WHERE el.ID_Lote = %s AND el.Completado = 0
                """, (lote_info['ID_Lote'],))
                
                if etapa_actual:
                    lote_info['ID_Etapa_Actual'] = etapa_actual[0]['ID_Etapa']
                    lote_info['Nombre_Etapa'] = etapa_actual[0]['Nombre_Etapa']
                else:
                    return f"❌ El lote {lote_info['Codigo_Lote']} no tiene una etapa activa."
            
            lote_actual = lote_info["Codigo_Lote"]
            etapa_actual = lote_info["Nombre_Etapa"]
            id_etapa_actual = lote_info["ID_Etapa_Actual"]
            id_lote = lote_info["ID_Lote"]
            
            print(f"🔧 DEBUG: Lote: {lote_actual}, Etapa actual: {etapa_actual} (ID: {id_etapa_actual})")
            
            # 🎯 VERIFICAR SI PUEDE AVANZAR (NO tiene datos pendientes)
            if not puede_avanzar_etapa(id_lote):
                # Obtener próximo parámetro pendiente
                parametro_pendiente = obtener_proximo_parametro_pendiente(id_lote)
                if parametro_pendiente:
                    return f"❌ **No podés avanzar de etapa**\n\n📝 **Falta registrar:** {parametro_pendiente['Parametro_Solicitado']}\n💡 **Ejemplo:** '{parametro_pendiente['Parametro_Solicitado']} {parametro_pendiente.get('Valor_Optimo', '')}'"
                else:
                    return "❌ No podés avanzar de etapa. Hay datos pendientes por registrar."
            
            # 🎯 DETERMINAR ETAPA DESTINO
            if accion == "avanzar" or etapa_id == "siguiente":
                # Avanzar a la siguiente etapa
                if id_etapa_actual >= 8:  # Si está en la última etapa (8 = Envasado)
                    return f"❌ El lote {lote_actual} ya está en la última etapa ({etapa_actual}). No se puede avanzar más."
                
                id_etapa_destino = id_etapa_actual + 1
                
                # Obtener nombre de la etapa destino
                etapa_destino_info = db.ejecutar_consulta(
                    "SELECT Nombre_Etapa FROM Etapa_Produccion WHERE ID_Etapa = %s",
                    (id_etapa_destino,)
                )
                
                if not etapa_destino_info:
                    return f"❌ Error: No se encontró la etapa con ID {id_etapa_destino}"
                
                etapa_destino = etapa_destino_info[0]["Nombre_Etapa"]
                
            else:
                # Ir a una etapa específica
                id_etapa_destino = etapa_id
                etapa_destino = etapa_destino  # Usar el nombre ya extraído
            
            print(f"🔧 DEBUG: Avanzando a etapa: {etapa_destino} (ID: {id_etapa_destino})")
            
            # Obtener conocimiento de la nueva etapa
            conocimiento = neo4j_db.obtener_conocimiento_etapa(etapa_destino)
            
            # Avanzar etapa
            resultado = avanzar_etapa_lote(id_lote, id_etapa_destino)
            
            if not resultado:
                return f"❌ Error avanzando a {etapa_destino}. Revisá los logs."
            
            # 🎯 CONSTRUIR RESPUESTA MEJORADA
            respuesta = f"🔄 **ETAPA AVANZADA EXITOSAMENTE** ✅\n\n"
            respuesta += f"**Lote:** {lote_actual}\n"
            respuesta += f"**De:** {etapa_actual}\n" 
            respuesta += f"**A:** {etapa_destino}\n\n"
            
            if conocimiento and conocimiento.get('descripcion'):
                respuesta += f"**📋 PROCEDIMIENTO ACTUAL:**\n{conocimiento['descripcion']}\n\n"
            
            if conocimiento and conocimiento.get('parametros'):
                respuesta += "**🎯 PARÁMETROS A CONTROLAR:**\n"
                for param in conocimiento['parametros'][:3]:
                    crit_icon = "🔴" if param.get('criticidad') == 'critica' else "🟡" if param.get('criticidad') == 'alta' else "🔵"
                    respuesta += f"• {crit_icon} {param.get('parametro', 'N/A')}: {param.get('rango', 'N/A')} {param.get('unidad', '')}\n"
            
            if conocimiento and conocimiento.get('buenas_practicas'):
                respuesta += "\n**✅ BUENAS PRÁCTICAS:**\n"
                for practica in conocimiento['buenas_practicas'][:3]:
                    respuesta += f"• {practica}\n"
            
            # Agregar tiempo estimado si está disponible
            if conocimiento and conocimiento.get('duracion_estimada'):
                respuesta += f"\n**⏱️ Duración estimada:** {conocimiento['duracion_estimada']}\n"
            
            # 🆕 SISTEMA DE REGISTRO DE DATOS OBLIGATORIO
            parametros_etapa = obtener_parametros_etapa_mejorado(id_etapa_destino)
        
            # 🎯 DETECTAR SI ES ENVASADO PARA CONSUMIR BOLSAS
            if etapa_destino == "Envasado al vacío":
                print("🎯 SISTEMA: Etapa de envasado detectada, consumiendo bolsas...")
                try:
                    from db_utils import consumir_bolsas
                    
                    # Obtener la cantidad de bolsas que se van a usar
                    # Por ahora usamos 40 como ejemplo, pero podés hacerlo más inteligente
                    cantidad_bolsas = 40
                    print(f"🎯 SISTEMA: Consumiendo {cantidad_bolsas} bolsas del inventario")
                    
                    resultado_consumo = consumir_bolsas(cantidad_bolsas)
                    if resultado_consumo:
                        print("✅ SISTEMA: Bolsas consumidas exitosamente del inventario")
                    else:
                        print("⚠️ SISTEMA: No se pudieron consumir las bolsas, pero continuamos...")
                        
                except Exception as e:
                    print(f"⚠️ SISTEMA: Error consumiendo bolsas: {e}")
                    # No bloqueamos el proceso si falla el consumo de bolsas

            if parametros_etapa:
                # Crear solicitudes de datos pendientes
                crear_solicitudes_datos(id_lote, id_etapa_destino)
                
                # Obtener el primer parámetro pendiente
                primer_parametro = obtener_proximo_parametro_pendiente(id_lote)
                
                if primer_parametro:
                    # 🆕 OBTENER INFORMACIÓN COMPLETA DEL PARÁMETRO
                    param_info = db.ejecutar_consulta("""
                        SELECT Parametro, Tipo_Dato, Valor_Optimo, Unidad, Descripcion_Amigable
                        FROM Parametros_Etapa_Completo 
                        WHERE Parametro = %s
                    """, (primer_parametro['Parametro_Solicitado'],))
                    
                    if param_info:
                        param_data = param_info[0]
                        # 🆕 GUARDAR INFORMACIÓN COMPLETA EN EL CONTEXTO
                        self.contexto_conversacion = {
                            'esperando_dato': True,
                            'id_lote': id_lote,
                            'parametro_actual': param_data['Parametro'],
                            'tipo_dato': param_data.get('Tipo_Dato', 'numero'),
                            'descripcion_amigable': param_data.get('Descripcion_Amigable', ''),
                            'opciones': param_data.get('Valor_Optimo', ''),
                            'unidad_actual': param_data.get('Unidad', ''),
                            'valor_optimo': param_data.get('Valor_Optimo', '')
                        }
                        
                        # 🆕 CONSTRUIR MENSAJE SEGÚN EL TIPO DE DATO
                        pregunta_dato = f"\n\n--- 📝 REGISTRO REQUERIDO ---\n\n"
                        pregunta_dato += f"**{param_data.get('Descripcion_Amigable', param_data['Parametro'])}**\n"
                        
                        if param_data.get('Tipo_Dato') == 'numero':
                            if param_data.get('Valor_Optimo'):
                                pregunta_dato += f"💡 **Valor óptimo:** {param_data['Valor_Optimo']} {param_data.get('Unidad', '')}\n"
                            pregunta_dato += f"\n🔢 **Por favor, ingresá el número:**"
                        
                        elif param_data.get('Tipo_Dato') == 'opcion':
                            if param_data.get('Valor_Optimo'):
                                pregunta_dato += f"💡 **Opciones disponibles:** {param_data['Valor_Optimo']}\n"
                            pregunta_dato += f"\n📋 **Por favor, elegí una opción:**"
                        
                        elif param_data.get('Tipo_Dato') == 'texto':
                            if param_data.get('Valor_Optimo'):
                                pregunta_dato += f"💡 **Ejemplo:** {param_data['Valor_Optimo']}\n"
                            pregunta_dato += f"\n📝 **Por favor, describí:**"
                        
                        else:
                            pregunta_dato += f"\n💡 **Ingresá el valor:**"
                        
                        return respuesta + pregunta_dato
            
            return respuesta
            
        except Exception as e:
            print(f"❌ ERROR en _procesar_avanzar_etapa: {e}")
            import traceback
            traceback.print_exc()
            return f"❌ Ocurrió un error avanzando la etapa: {str(e)}"

    def _procesar_procedimiento(self, detalles: Dict) -> str:
        """Procesar consulta de procedimiento - VERSIÓN MEJORADA CON TEMAS ESPECÍFICOS"""
        etapa_consulta = detalles.get("etapa_consulta", "general")
        etapa_key = detalles.get("etapa_key", "general")
        
        print(f"🔍 Buscando procedimiento para: '{etapa_consulta}' (key: {etapa_key})")
        
        # 🆕 DETECCIÓN MEJORADA DE TEMAS ESPECÍFICOS
        temas_especificos = {
            "temperatura": "Fermentación sólida",
            "ph": "Remojo y fermentación láctica", 
            "fermentacion": "Fermentación sólida",
            "coccion": "Cocción",
            "inoculacion": "Inoculación",
            "congelacion": "Congelación",
            "envasado": "Envasado al vacío",
            "limpieza": "Pesado y limpieza",
            "partido": "Partido y separación de cáscara",
            "separacion": "Partido y separación de cáscara",  # 🆕 NUEVO
            "cascara": "Partido y separación de cáscara",     # 🆕 NUEVO
            "molino": "Partido y separación de cáscara",      # 🆕 NUEVO
            "remojo": "Remojo y fermentación láctica",
            "secado": "SecadoSuperficial"                     # 🆕 NUEVO
        }
        
        # Si el usuario pregunta por un tema específico, redirigir a la etapa correspondiente
        if etapa_key in temas_especificos:
            etapa_consulta = temas_especificos[etapa_key]
            print(f"🎯 Redirigiendo '{etapa_key}' -> '{etapa_consulta}'")
        
        if etapa_consulta != "general":
            conocimiento = neo4j_db.obtener_conocimiento_etapa(etapa_consulta)
            
            if conocimiento and conocimiento.get('descripcion'):
                respuesta = f"📖 **PROCEDIMIENTO: {etapa_consulta.upper()}**\n\n"
                respuesta += f"{conocimiento['descripcion']}\n\n"
                
                if conocimiento.get('buenas_practicas'):
                    respuesta += "**✅ BUENAS PRÁCTICAS:**\n"
                    for practica in conocimiento['buenas_practicas'][:4]:
                        respuesta += f"• {practica}\n"
                
                if conocimiento.get('parametros'):
                    respuesta += "\n**🎯 PARÁMETROS CRÍTICOS:**\n"
                    for param in conocimiento['parametros'][:3]:
                        crit_icon = "🔴" if param.get('criticidad') == 'critica' else "🟡" if param.get('criticidad') == 'alta' else "🔵"
                        rango = param.get('rango', 'N/A')
                        unidad = param.get('unidad', '')
                        respuesta += f"• {crit_icon} **{param['parametro']}:** {rango} {unidad}\n"
                
                if conocimiento.get('duracion_estimada'):
                    respuesta += f"\n**⏱️ Duración estimada:** {conocimiento['duracion_estimada']}\n"
                
                # 🆕 AGREGAR CONSEJO DE USO
                respuesta += f"\n💡 **Para avanzar a esta etapa:** usa 'avanzar etapa' o el nombre específico"
                
                return respuesta
            else:
                return f"❌ No encontré información detallada para **{etapa_consulta}**\n\n💡 **Etapas disponibles:** Pesado, Remojo, Partido, Cocción, Inoculación, Fermentación, Congelación, Envasado"
        
        # Respuesta general mejorada
        return "📋 **PROCESO COMPLETO DE TEMPEH:**\n\n" \
            "1. 🏷️ **Pesado y limpieza** - Selección y limpieza de granos\n" \
            "2. 💧 **Remojo y fermentación láctica** - Hidratación y ajuste de pH\n" \
            "3. 🔨 **Partido y separación** - División de granos y remoción de cáscara\n" \
            "4. 🍲 **Cocción** - Eliminación de antinutrientes\n" \
            "5. 🧫 **Inoculación** - Aplicación del hongo Rhizopus oligosporus\n" \
            "6. 🌡️ **Fermentación sólida** - Desarrollo del micelio (48h)\n" \
            "7. ❄️ **Congelación** - Detención del proceso\n" \
            "8. 📦 **Envasado al vacío** - Empaquetado final\n\n" \
            "**💡 Podés consultar:** 'procedimiento fermentación', 'procedimiento temperatura', 'procedimiento ph'"
    
    def _procesar_despedida(self) -> str:
        """Procesar despedidas"""
        return "¡Chau! 👋 Que tengas un excelente día. Recordá que estoy aquí para ayudarte cuando necesites asistencia con la producción de tempeh."
    
    # En langchain_utils.py, agregar esta función auxiliar
    def _obtener_lotes_disponibles_str(self) -> str:
        """Obtener string con lotes disponibles para mostrar en errores"""
        try:
            lotes = obtener_todos_lotes()
            if not lotes:
                return "No hay lotes en el sistema."
            
            # Tomar máximo 5 lotes para no saturar
            lotes_str = []
            for lote in lotes[:5]:
                estado = "✅ Activo" if lote.get('Estado') == 'en_proceso' else "⏸️ Inactivo"
                lotes_str.append(f"{lote['Codigo_Lote']} ({estado})")
            
            return ", ".join(lotes_str)
        except Exception as e:
            return f"Error obteniendo lotes: {e}"

    def _procesar_consulta_general(self, mensaje: str) -> str:
        """Procesar consultas generales MEJORADO"""
        # Obtener información del sistema
        lotes = obtener_todos_lotes()
        estado_actual = obtener_estado_lote_actual()
        
        if not lotes:
            return "🤖 **ASISTENTE UMAMI**\n\n¡Hola! No hay lotes en producción actualmente.\n\n**Podés:**\n• 🆕 Crear un nuevo lote\n• 📖 Consultar procedimientos\n• 🔧 Resolver problemas\n\n¿Por dónde empezamos?"
        
        respuesta = "🤖 **ASISTENTE UMAMI**\n\n"
        
        if estado_actual:
            respuesta += f"**Lote activo:** {estado_actual['Codigo_Lote']} en **{estado_actual['Nombre_Etapa']}**\n\n"
        
        respuesta += f"**Lotes en sistema:** {len(lotes)}\n"
        respuesta += "**¿En qué puedo ayudarte?**\n\n"
        respuesta += "• 🆕 `crear lote 500kg` - Nuevo lote\n"
        respuesta += "• 🔄 `avanzar etapa` - Siguiente etapa\n"
        respuesta += "• 🔄 `loteXYZ avanzar` - Lote específico\n"
        respuesta += "• 🔧 `problema temperatura` - Reportar problema\n"
        respuesta += "• 📖 `procedimiento fermentación` - Instrucciones\n"
        respuesta += "• 📊 `listar lotes` - Ver todos los lotes\n"
        
        return respuesta
    
    def _procesar_registro_dato(self, detalles: Dict) -> str:
        """Procesar registro de datos - VERSIÓN MEJORADA CON TIPOS"""
        try:
            mensaje = detalles.get("texto", "").strip()
            print(f"🔧 Procesando registro de dato: '{mensaje}'")
            
            # 🆕 VERIFICAR QUE TENEMOS CONTEXTO
            if not self.contexto_conversacion.get('esperando_dato'):
                return "🤔 No entiendo a qué parámetro te referís. ¿Podés ser más específico?"
            
            id_lote = self.contexto_conversacion['id_lote']
            parametro_actual = self.contexto_conversacion['parametro_actual']
            tipo_dato = self.contexto_conversacion.get('tipo_dato', 'numero')
            descripcion_amigable = self.contexto_conversacion.get('descripcion_amigable', '')
            opciones = self.contexto_conversacion.get('opciones', [])
            unidad_actual = self.contexto_conversacion.get('unidad_actual', '')
            valor_optimo = self.contexto_conversacion.get('valor_optimo', '')
            
            # 🎯 PROCESAR SEGÚN EL TIPO DE DATO
            valor_registrado = None
            mensaje_error = None
            
            if tipo_dato == 'numero':
                # Extraer valor numérico
                valor = self._extraer_valor_numerico(mensaje)
                if valor is not None:
                    valor_registrado = valor
                else:
                    mensaje_error = f"❌ Necesito un **número** para **{descripcion_amigable or parametro_actual}**"
                    if valor_optimo:
                        mensaje_error += f"\n\n💡 **Valor óptimo:** {valor_optimo} {unidad_actual}"
                    mensaje_error += f"\n\n📝 **Ejemplos:** 4.8, 12, 25.5"
            
            elif tipo_dato == 'opcion':
                # Buscar coincidencia con las opciones
                mensaje_lower = mensaje.lower()
                opciones_lista = [op.strip().lower() for op in opciones.split(',')] if opciones else []
                
                opcion_encontrada = None
                for opcion in opciones_lista:
                    if opcion in mensaje_lower or mensaje_lower in opcion:
                        opcion_encontrada = opcion.capitalize()
                        break
                
                if opcion_encontrada:
                    valor_registrado = opcion_encontrada
                else:
                    mensaje_error = f"❌ Necesito que elijas una **opción** para **{descripcion_amigable or parametro_actual}**"
                    if opciones:
                        mensaje_error += f"\n\n💡 **Opciones disponibles:** {opciones}"
                    mensaje_error += f"\n\n📝 **Ejemplo:** '{opciones_lista[0] if opciones_lista else 'Buena'}'"
            
            elif tipo_dato == 'texto':
                # Aceptar cualquier texto
                if mensaje and len(mensaje) > 1:
                    valor_registrado = mensaje
                else:
                    mensaje_error = f"❌ Necesito una **descripción** para **{descripcion_amigable or parametro_actual}**"
                    if valor_optimo:
                        mensaje_error += f"\n\n💡 **Ejemplo:** {valor_optimo}"
            
            else:  # Por defecto, tratar como número
                valor = self._extraer_valor_numerico(mensaje)
                if valor is not None:
                    valor_registrado = valor
                else:
                    mensaje_error = f"❌ No entendí el valor para **{descripcion_amigable or parametro_actual}**"
            
            # 🚨 SI HAY ERROR, MOSTRAR MENSAJE ESPECÍFICO
            if mensaje_error:
                return mensaje_error
            
            # 🎯 REGISTRAR EL DATO
            if registrar_dato_lote(id_lote, parametro_actual.lower(), valor_registrado):
                # 🎯 VERIFICAR SI HAY MÁS DATOS PENDIENTES
                siguiente_parametro = obtener_proximo_parametro_pendiente(id_lote)
                
                if not siguiente_parametro:
                    # 🎉 TODOS LOS DATOS COMPLETOS
                    marcar_datos_completados(id_lote)
                    # 🆕 LIMPIAR CONTEXTO
                    self.contexto_conversacion = {}
                    
                    return f"✅ **{descripcion_amigable or parametro_actual} registrado:** {valor_registrado} {unidad_actual}\n\n🎉 **¡Todos los datos están completos!**\n\n💡 **Ahora podés avanzar a la siguiente etapa con 'avanzar etapa'**"
                else:
                    # 🆕 OBTENER INFORMACIÓN DEL SIGUIENTE PARÁMETRO
                    siguiente_info = db.ejecutar_consulta("""
                        SELECT Parametro, Tipo_Dato, Valor_Optimo, Unidad, Descripcion_Amigable
                        FROM Parametros_Etapa_Completo 
                        WHERE Parametro = %s
                    """, (siguiente_parametro['Parametro_Solicitado'],))
                    
                    if siguiente_info:
                        sig_param = siguiente_info[0]
                        # 🆕 ACTUALIZAR CONTEXTO CON INFORMACIÓN COMPLETA
                        self.contexto_conversacion = {
                            'esperando_dato': True,
                            'id_lote': id_lote,
                            'parametro_actual': sig_param['Parametro'],
                            'tipo_dato': sig_param.get('Tipo_Dato', 'numero'),
                            'descripcion_amigable': sig_param.get('Descripcion_Amigable', ''),
                            'opciones': sig_param.get('Valor_Optimo', ''),
                            'unidad_actual': sig_param.get('Unidad', ''),
                            'valor_optimo': sig_param.get('Valor_Optimo', '')
                        }
                        
                        # 🆕 CONSTRUIR MENSAJE SEGÚN EL TIPO
                        siguiente_mensaje = f"✅ **{descripcion_amigable or parametro_actual} registrado:** {valor_registrado} {unidad_actual}\n\n"
                        siguiente_mensaje += f"📝 **Siguiente dato:** {sig_param.get('Descripcion_Amigable', sig_param['Parametro'])}\n"
                        
                        if sig_param.get('Tipo_Dato') == 'numero':
                            if sig_param.get('Valor_Optimo'):
                                siguiente_mensaje += f"💡 **Valor óptimo:** {sig_param['Valor_Optimo']} {sig_param.get('Unidad', '')}\n"
                            siguiente_mensaje += f"\n🔢 **Ingresá el número:**"
                        
                        elif sig_param.get('Tipo_Dato') == 'opcion':
                            if sig_param.get('Valor_Optimo'):
                                siguiente_mensaje += f"💡 **Opciones:** {sig_param['Valor_Optimo']}\n"
                            siguiente_mensaje += f"\n📋 **Elegí una opción:**"
                        
                        elif sig_param.get('Tipo_Dato') == 'texto':
                            if sig_param.get('Valor_Optimo'):
                                siguiente_mensaje += f"💡 **Ejemplo:** {sig_param['Valor_Optimo']}\n"
                            siguiente_mensaje += f"\n📝 **Describí:**"
                        
                        else:
                            siguiente_mensaje += f"\n💡 **Ingresá el valor:**"
                        
                        return siguiente_mensaje
                    else:
                        # Fallback si no encuentra la info
                        self.contexto_conversacion = {
                            'esperando_dato': True,
                            'id_lote': id_lote,
                            'parametro_actual': siguiente_parametro['Parametro_Solicitado']
                        }
                        return f"✅ Dato registrado. Siguiente: {siguiente_parametro['Parametro_Solicitado']}"
            else:
                return "❌ Error registrando el dato. Intentá nuevamente."
                
        except Exception as e:
            print(f"❌ Error en _procesar_registro_dato: {e}")
            import traceback
            traceback.print_exc()
            return f"❌ Error procesando registro: {str(e)}"

    def _extraer_valor_numerico(self, mensaje: str) -> Optional[float]:
        """Extraer valor numérico de forma robusta - VERSIÓN CORREGIDA"""
        try:
            # Limpiar el mensaje y preservar signos negativos
            mensaje_limpio = mensaje.replace(',', '.').strip()
            
            # Buscar patrones numéricos que incluyan signo negativo
            patrones = [
                r'^([-]?\d+[.,]?\d*)$',  # Solo número: -5, -5.6, 5,6
                r'([-]?\d+[.,]?\d*)',    # Número dentro de texto
            ]
            
            for patron in patrones:
                match = re.search(patron, mensaje_limpio)
                if match:
                    valor_str = match.group(1).replace(',', '.')
                    print(f"🔧 DEBUG: Valor extraído: '{valor_str}'")
                    return float(valor_str)
            
            # Si no encuentra con patrones, intentar conversión directa
            try:
                return float(mensaje_limpio)
            except ValueError:
                return None
                
        except (ValueError, AttributeError) as e:
            print(f"❌ Error extrayendo valor numérico: {e}")
            return None

# Instancia global
generador = GeneradorRespuestas()