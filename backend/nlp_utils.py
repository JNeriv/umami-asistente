# backend/nlp_utils.py
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from typing import Dict, List, Any
import re

class ClasificadorDesviaciones:
    """Clasificador NLP para desviaciones en producción de tempeh"""
    
    def __init__(self):
        self.modelo = None
        self._entrenar_modelo()
    
    def _entrenar_modelo(self):
        """Entrenar modelo NLP con dataset expandido y datos reales de Neo4j"""
        # 🎯 DATASET EXPANDIDO BASADO EN TUS DATOS REALES + SIMULADOS
        data_train = [
            # === DATOS REALES DE TU NEO4J ===
            ("Temperatura de fermentación demasiado alta", "Crítico"),
            ("Temperatura de fermentación demasiado baja", "Alerta"), 
            ("pH fuera de rango óptimo", "Alerta"),
            
            # === DATOS SIMULADOS EXPANDIDOS ===
            ("Temperatura sobre 35 grados", "Crítico"),
            ("Temperatura bajo 25 grados", "Alerta"),
            ("PH menor a 4", "Crítico"),
            ("PH mayor a 6", "Alerta"),
            ("Humedad muy baja", "Alerta"),
            ("Humedad excesiva", "Alerta"),
            ("Micelio no crece", "Crítico"),
            ("Color oscuro anormal", "Crítico"),
            ("Olor extraño", "Crítico"),
            ("Textura muy blanda", "Alerta"),
            ("Fermentación lenta", "Alerta"),
            ("Fermentación muy rápida", "Alerta"),
            ("Bolsas rotas", "Alerta"),
            ("Sellado deficiente", "Alerta"),
            ("Contaminación visible", "Crítico"),
            ("Equipo descalibrado", "Alerta"),
            ("Proceso normal", "Normal"),
            ("Parámetros dentro de rango", "Normal"),
            ("Todo correcto", "Normal"),
            ("Sin problemas", "Normal"),
            ("Calidad óptima", "Normal")
        ]
        
        df_train = pd.DataFrame(data_train, columns=["texto", "clase"])
        
        self.modelo = Pipeline([
            ('tfidf', TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=100,
                stop_words=['de', 'la', 'el', 'en', 'y', 'que']
            )),
            ('clf', LogisticRegression(random_state=42))
        ])
        
        self.modelo.fit(df_train["texto"], df_train["clase"])
        print("✅ Modelo NLP entrenado con dataset expandido")
        print(f"   - Clases: {list(self.modelo.classes_)}")
        print(f"   - Ejemplos entrenados: {len(df_train)}")
    
    def clasificar_problema(self, descripcion: str) -> Dict[str, Any]:
        """Clasificar problema reportado por el usuario"""
        try:
            if not self.modelo:
                self._entrenar_modelo()
            
            # Preprocesar texto
            texto_limpio = self._limpiar_texto(descripcion)
            
            # Predecir
            prediccion = self.modelo.predict([texto_limpio])[0]
            probabilidades = self.modelo.predict_proba([texto_limpio])[0]
            confianza = max(probabilidades)
            
            # Obtener todas las probabilidades
            prob_dict = dict(zip(self.modelo.classes_, probabilidades))
            
            print(f"🎯 NLP: '{descripcion}' -> {prediccion} (confianza: {confianza:.2f})")
            
            return {
                "clasificacion": prediccion,
                "confianza": confianza,
                "probabilidades": prob_dict,
                "texto_analizado": texto_limpio
            }
            
        except Exception as e:
            print(f"❌ Error en clasificación NLP: {e}")
            return {
                "clasificacion": "Alerta", 
                "confianza": 0.5,
                "probabilidades": {"Alerta": 0.5, "Crítico": 0.3, "Normal": 0.2},
                "texto_analizado": descripcion
            }
    
    def _limpiar_texto(self, texto: str) -> str:
        """Limpiar y normalizar texto para NLP"""
        # Convertir a minúsculas
        texto = texto.lower()
        
        # Remover caracteres especiales pero mantener números y letras
        texto = re.sub(r'[^\w\s]', ' ', texto)
        
        # Remover espacios extras
        texto = re.sub(r'\s+', ' ', texto).strip()
        
        return texto
    
    def obtener_recomendaciones(self, clasificacion: str, tipo_problema: str = None) -> List[str]:
        """Obtener recomendaciones basadas en la clasificación"""
        
        recomendaciones = {
            "Crítico": [
                "🆘 DETENER PROCESO INMEDIATAMENTE",
                "🔍 AISLAR LOTE AFECTADO", 
                "📞 NOTIFICAR A SUPERVISOR",
                "🚨 REVISIÓN URGENTE DE EQUIPOS",
                "📋 DOCUMENTAR INCIDENTE COMPLETO"
            ],
            "Alerta": [
                "⚠️ INCREMENTAR MONITOREO",
                "📊 VERIFICAR PARÁMETROS CRÍTICOS",
                "🔧 AJUSTAR CONFIGURACIONES",
                "📝 REGISTRAR OBSERVACIONES",
                "⏰ PLANEAR ACCIÓN CORRECTIVA EN 24H"
            ],
            "Normal": [
                "✅ CONTINUAR MONITOREO RUTINARIO",
                "📈 MANTENER PARÁMETROS ACTUALES",
                "🔍 OBSERVAR TENDENCIAS",
                "📋 DOCUMENTAR NORMALIDAD"
            ]
        }
        
        return recomendaciones.get(clasificacion, ["⏳ Consultar con supervisor"])

# Instancia global
clasificador_nlp = ClasificadorDesviaciones()