import subprocess

def test_mistral():
    try:
        process = subprocess.Popen(
            ["ollama", "run", "mistral"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8"
        )
        
        prompt = "Hola, responde brevemente: ¿qué es el tempeh?"
        stdout, stderr = process.communicate(input=prompt + "\n")
        
        if process.returncode == 0:
            print("✅ Mistral funciona correctamente!")
            print("Respuesta:", stdout)
        else:
            print("❌ Error:", stderr)
            
    except Exception as e:
        print("❌ Error general:", e)

if __name__ == "__main__":
    test_mistral()