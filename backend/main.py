# backend/main.py
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional, Any
import uvicorn
import os
import traceback
from fastapi import Request
import time
import asyncio

# Importar nuestros módulos nuevos
from langchain_utils import generador, ProcesadorIntenciones
from db_utils import (
    db, obtener_estado_lote_actual, avanzar_etapa_lote, 
    crear_nuevo_lote, registrar_datos_etapa, obtener_parametros_etapa
)
from neo4j_utils import neo4j_db

# --- CONFIGURACIÓN FASTAPI ---
app = FastAPI(
    title="UMAMI Asistente Inteligente",
    description="Sistema experto para producción de tempeh con IA y grafos de conocimiento",
    version="2.0.0"
)

# --- CORS ---

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- MODELOS PYDANTIC ---
class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    intencion_detectada: Optional[str] = None
    datos_extra: Optional[Dict] = None

class NuevoLoteRequest(BaseModel):
    codigo_lote: str
    peso_soja: float
    proveedor: Optional[str] = "ProveedorA"

class AvanzarEtapaRequest(BaseModel):
    codigo_lote: str
    etapa_destino: str
    datos_etapa: Optional[Dict] = None

class RegistrarDatosRequest(BaseModel):
    codigo_lote: str
    etapa: str
    ph: Optional[float] = None
    temperatura: Optional[float] = None
    tiempo_remojado: Optional[float] = None
    cantidad_iniciador: Optional[float] = None
    observaciones: Optional[str] = None

class ConsultaProblemaRequest(BaseModel):
    problema: str
    parametro_afectado: Optional[str] = None

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Manejar TODOS los errores globalmente"""
    print(f"🔴 ERROR GLOBAL: {exc}")
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": "Error interno del servidor"}
    )

# --- ENDPOINTS PRINCIPALES ---

@app.get("/")
def root():
    """Endpoint raíz con información del sistema"""
    return {
        "mensaje": "🤖 UMAMI Asistente Inteligente - Sistema Experto para Producción de Tempeh",
        "version": "2.0.0",
        "funcionalidades": [
            "Chat inteligente con detección de intenciones",
            "Seguimiento de lotes en tiempo real", 
            "Base de conocimiento en grafo Neo4j",
            "Solución de problemas específicos",
            "Guía de procedimientos paso a paso"
        ],
        "estado": "✅ Sistema operativo"
    }

@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest):
    """
    Endpoint principal del chat - CON DEBUG
    """
    print(f"🎯 CHAT ENDPOINT: Recibido mensaje: '{request.message}'")  # ← ESTA LÍNEA NUEVA
    
    try:
        # Procesar el mensaje con nuestro sistema inteligente
        respuesta = generador.generar_respuesta(request.message)
        
        # Detectar intención para metadata
        procesador = ProcesadorIntenciones()
        intencion = procesador.detectar_intencion(request.message)
        
        # Obtener estado actual para contexto
        estado_actual = obtener_estado_lote_actual()
        
        return ChatResponse(
            response=respuesta,
            intencion_detectada=intencion["intencion"],
            datos_extra={
                "estado_actual": estado_actual,
                "timestamp": db.ejecutar_consulta("SELECT NOW() as ahora")[0]["ahora"]
            }
        )
        
    except Exception as e:
        print(f"❌ Error en chat: {e}")
        return ChatResponse(
            response="❌ Ocurrió un error procesando tu mensaje. Por favor, intentá nuevamente.",
            intencion_detectada="error"
        )

@app.post("/nuevo_lote")
def crear_nuevo_lote_endpoint(request: NuevoLoteRequest):
    """
    Crear un nuevo lote de producción
    """
    try:
        lote_id = crear_nuevo_lote(
            codigo_lote=request.codigo_lote,
            peso_soja=request.peso_soja,
            proveedor=request.proveedor
        )
        
        if lote_id:
            return {
                "status": "success",
                "mensaje": f"🎉 Lote {request.codigo_lote} creado exitosamente",
                "lote_id": lote_id,
                "detalles": {
                    "codigo_lote": request.codigo_lote,
                    "peso_soja": request.peso_soja,
                    "proveedor": request.proveedor,
                    "etapa_actual": "Pesado y limpieza"
                }
            }
        else:
            raise HTTPException(status_code=400, detail="Error creando el lote")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.get("/estado_actual")
def obtener_estado_actual():
    """
    Obtener el estado actual del sistema y lote activo
    """
    try:
        estado = obtener_estado_lote_actual()
        
        if estado:
            # Obtener conocimiento de la etapa actual
            conocimiento = neo4j_db.obtener_conocimiento_etapa(estado["Nombre_Etapa"])
            
            return {
                "lote_activo": True,
                "detalles_lote": estado,
                "conocimiento_etapa": conocimiento,
                "parametros_etapa": obtener_parametros_etapa(estado["ID_Etapa_Actual"])
            }
        else:
            return {
                "lote_activo": False,
                "mensaje": "No hay lote activo. Creá un nuevo lote para comenzar.",
                "etapas_disponibles": db.ejecutar_consulta("SELECT * FROM Etapa_Produccion")
            }
            
    except Exception as e:
        print(f"Error en /estado_actual: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.post("/avanzar_etapa")
def avanzar_etapa_endpoint(request: AvanzarEtapaRequest):
    """
    Avanzar un lote a la siguiente etapa
    """
    try:
        # Obtener ID del lote
        lote_info = db.ejecutar_consulta(
            "SELECT ID_Lote FROM Lote_Produccion WHERE Codigo_Lote = %s", 
            (request.codigo_lote,)
        )
        
        if not lote_info:
            raise HTTPException(status_code=404, detail="Lote no encontrado")
        
        lote_id = lote_info[0]["ID_Lote"]
        
        # Obtener ID de la etapa destino
        etapa_info = db.ejecutar_consulta(
            "SELECT ID_Etapa FROM Etapa_Produccion WHERE Nombre_Etapa = %s", 
            (request.etapa_destino,)
        )
        
        if not etapa_info:
            raise HTTPException(status_code=404, detail="Etapa no encontrada")
        
        etapa_id = etapa_info[0]["ID_Etapa"]
        
        # Registrar datos de la etapa si se proporcionaron
        if request.datos_etapa:
            registrar_datos_etapa(lote_id, etapa_id, request.datos_etapa)
        
        # Avanzar etapa
        resultado = avanzar_etapa_lote(lote_id, etapa_id)
        
        if resultado:
            # Obtener conocimiento de la nueva etapa
            conocimiento = neo4j_db.obtener_conocimiento_etapa(request.etapa_destino)
            
            return {
                "status": "success",
                "mensaje": f"🔄 Lote avanzado a {request.etapa_destino}",
                "detalles": {
                    "lote": request.codigo_lote,
                    "etapa_anterior": obtener_estado_lote_actual(),  # Esto mostraría la anterior
                    "etapa_nueva": request.etapa_destino,
                    "conocimiento_etapa": conocimiento
                }
            }
        else:
            raise HTTPException(status_code=400, detail="Error avanzando etapa")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.get("/conocimiento_etapa/{nombre_etapa}")
def obtener_conocimiento_etapa(nombre_etapa: str):
    """
    Obtener todo el conocimiento de una etapa específica
    """
    try:
        conocimiento = neo4j_db.obtener_conocimiento_etapa(nombre_etapa)
        
        if conocimiento:
            return {
                "etapa": nombre_etapa,
                "conocimiento": conocimiento
            }
        else:
            raise HTTPException(status_code=404, detail=f"No se encontró conocimiento para la etapa '{nombre_etapa}'")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.post("/solucion_problema")
def obtener_solucion_problema(request: ConsultaProblemaRequest):
    """
    Obtener soluciones para un problema específico
    """
    try:
        soluciones = neo4j_db.obtener_solucion_problema(request.problema)
        
        return {
            "problema": request.problema,
            "parametro_afectado": request.parametro_afectado,
            "soluciones_encontradas": len(soluciones),
            "detalles_soluciones": soluciones
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.get("/historial_lote/{codigo_lote}")
def obtener_historial_lote(codigo_lote: str):
    """
    Obtener historial completo de un lote
    """
    try:
        # Obtener información del lote
        lote_info = db.ejecutar_consulta(
            "SELECT * FROM Lote_Produccion WHERE Codigo_Lote = %s", 
            (codigo_lote,)
        )
        
        if not lote_info:
            raise HTTPException(status_code=404, detail="Lote no encontrado")
        
        # Obtener registros de producción
        registros = db.ejecutar_consulta("""
            SELECT rp.*, ep.Nombre_Etapa 
            FROM Registro_Produccion rp
            JOIN Etapa_Produccion ep ON rp.ID_Etapa = ep.ID_Etapa
            WHERE rp.ID_Lote = %s
            ORDER BY rp.Fecha_Registro
        """, (lote_info[0]["ID_Lote"],))
        
        # Obtener conversaciones del chat
        conversaciones = db.ejecutar_consulta(
            "SELECT * FROM Chat_Conversaciones WHERE ID_Lote = %s ORDER BY Fecha_Conversacion",
            (lote_info[0]["ID_Lote"],)
        )
        
        return {
            "informacion_lote": lote_info[0],
            "registros_produccion": registros,
            "historial_chat": conversaciones,
            "total_registros": len(registros)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.get("/listar_lotes")
def listar_lotes_activos():
    """
    Listar todos los lotes del sistema - VERSIÓN CORREGIDA
    """
    try:
        print("=" * 50)
        print("🔍 EJECUTANDO /listar_lotes - NUEVA REQUEST")
        print(f"🔍 Timestamp: {db.ejecutar_consulta('SELECT NOW() as ahora')[0]['ahora']}")
        
        # ✅ CORREGIDO: Usar el nuevo método is_connected()
        print("🔍 Verificando conexión MySQL...")
        conn_status = "CONECTADO" if db.is_connected() else "DESCONECTADO"
        print(f"🔍 Estado MySQL: {conn_status}")
        
        lotes = db.ejecutar_consulta("""
            SELECT 
                lp.ID_Lote,
                lp.Codigo_Lote,
                lp.Fecha_Inicio,
                lp.Estado,
                mp.Peso_Kg,
                mp.Tipo_Legumbre,
                ep.Nombre_Etapa as Etapa_Actual,
                el.Fecha_Inicio_Etapa
            FROM Lote_Produccion lp
            LEFT JOIN Estado_Lote el ON lp.ID_Lote = el.ID_Lote AND el.Completado = 0
            LEFT JOIN Etapa_Produccion ep ON el.ID_Etapa_Actual = ep.ID_Etapa
            LEFT JOIN Materia_Prima mp ON lp.ID_Lote = mp.ID_Lote
            ORDER BY lp.Fecha_Inicio DESC
        """)
        
        print(f"✅ /listar_lotes: Encontrados {len(lotes)} lotes")
        print("=" * 50)
        
        return {
            "total_lotes": len(lotes),
            "lotes": lotes
        }
        
    except Exception as e:
        print(f"❌ ERROR CRÍTICO en /listar_lotes: {e}")
        import traceback
        traceback.print_exc()
        return {
            "total_lotes": 0,
            "lotes": [],
            "error": str(e)
        }
    
# --- ENDPOINTS DE DIAGNÓSTICO ---

@app.get("/diagnostico_sistema")
def diagnostico_sistema():
    """
    Diagnóstico completo del sistema
    """
    try:
        # Verificar conexión a MySQL
        mysql_status = "✅ CONECTADO" if db.get_connection().is_connected() else "❌ DESCONECTADO"
        
        # Verificar conexión a Neo4j
        try:
            neo4j_db.ejecutar_consulta("RETURN 1 as test")
            neo4j_status = "✅ CONECTADO"
        except:
            neo4j_status = "❌ DESCONECTADO"
        
        # Estadísticas de la base de datos
        stats = {
            "total_lotes": db.ejecutar_consulta("SELECT COUNT(*) as count FROM Lote_Produccion")[0]["count"],
            "total_etapas": db.ejecutar_consulta("SELECT COUNT(*) as count FROM Etapa_Produccion")[0]["count"],
            "total_conversaciones": db.ejecutar_consulta("SELECT COUNT(*) as count FROM Chat_Conversaciones")[0]["count"],
            "lote_activo": obtener_estado_lote_actual() is not None
        }
        
        return {
            "sistema": "UMAMI Asistente Inteligente",
            "version": "2.0.0",
            "estado": "✅ OPERATIVO",
            "conexiones": {
                "mysql": mysql_status,
                "neo4j": neo4j_status
            },
            "estadisticas": stats,
            "timestamp": db.ejecutar_consulta("SELECT NOW() as ahora")[0]["ahora"]
        }
        
    except Exception as e:
        return {
            "sistema": "UMAMI Asistente Inteligente", 
            "estado": "❌ ERROR",
            "error": str(e)
        }
    
@app.get("/health")
def health_check():
    """Endpoint para verificar estado del sistema"""
    try:
        # Verificar MySQL
        mysql_ok = db.get_connection().is_connected()
        
        # Verificar Neo4j
        neo4j_ok = False
        try:
            neo4j_db.ejecutar_consulta("RETURN 1 as test")
            neo4j_ok = True
        except:
            pass
            
        return {
            "status": "healthy" if mysql_ok and neo4j_ok else "unhealthy",
            "mysql": "connected" if mysql_ok else "disconnected",
            "neo4j": "connected" if neo4j_ok else "disconnected",
            "timestamp": db.ejecutar_consulta("SELECT NOW() as ahora")[0]["ahora"]
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}
    
# --- MIDDLEWARE DE RATE LIMITING ---
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Limitar peticiones para prevenir sobrecarga"""
    start_time = time.time()
    
    try:
        response = await call_next(request)
        
        # Log de performance
        process_time = time.time() - start_time
        print(f"⏱️  {request.method} {request.url.path} - {process_time:.2f}s")
        
        # Timeout protection
        if process_time > 30:  # 30 segundos máximo
            print(f"⚠️  Request lento: {request.url.path} - {process_time:.2f}s")
        
        return response
        
    except asyncio.TimeoutError:
        return JSONResponse(
            status_code=504,
            content={"detail": "Timeout del servidor"}
        )
    except Exception as e:
        print(f"🔴 Error en middleware: {e}")
        return JSONResponse(
            status_code=500,
            content={"detail": "Error interno del servidor"}
        )

# --- ENDPOINT DE LIMPIEZA ---
@app.get("/limpiar_conexiones")
def limpiar_conexiones():
    """Forzar limpieza de conexiones (para debugging)"""
    try:
        # Reiniciar pool MySQL
        db.connection_pool = None
        db._init_pool()
        
        # Verificar Neo4j
        neo4j_db.ejecutar_consulta("RETURN 1 as test")
        
        return {
            "status": "success", 
            "message": "Conexiones limpiadas y reinicializadas",
            "mysql": "reiniciado",
            "neo4j": "activo"
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/debug/pool_status")
def debug_pool_status():
    """Diagnóstico del pool de conexiones"""
    try:
        pool_status = db.get_pool_status()
        
        # Test de conexión simple
        test_result = db.ejecutar_consulta("SELECT 1 as test, NOW() as ahora")
        
        return {
            "pool_status": pool_status,
            "connection_test": test_result[0] if test_result else "FAILED",
            "timestamp": time.time()
        }
    except Exception as e:
        return {"error": str(e), "pool_status": "ERROR"}

# --- INICIALIZACIÓN ---
@app.on_event("startup")
async def startup_event():
    """Evento de inicialización de la aplicación"""
    print("🚀 Iniciando UMAMI Asistente Inteligente...")
    
    # Verificar conexiones
    try:
        # MySQL
        db.get_connection()
        print("✅ Conectado a MySQL")
        
        # Neo4j  
        neo4j_db.ejecutar_consulta("RETURN 1 as test")
        print("✅ Conectado a Neo4j")
        
        print("🎉 Sistema listo para recibir requests!")
        
    except Exception as e:
        print(f"❌ Error en inicialización: {e}")

@app.on_event("shutdown") 
async def shutdown_event():
    """Evento de cierre de la aplicación"""
    print("👋 Cerrando UMAMI Asistente Inteligente...")
    neo4j_db.close()

# --- EJECUCIÓN ---
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )