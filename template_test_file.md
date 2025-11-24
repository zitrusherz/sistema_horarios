# Recomendación 2: Script "Standalone"

> Útil si es una prueba más compleja que quieres guardar y volver a ejecutar varias veces.

---

## 1. Crear el archivo

Crea un archivo nuevo en la raíz de tu proyecto (junto a `manage.py`) y llámalo:


---

## 📄 2. Pega este código dentro de `probar_codigo.py`

```python
import os
import django

# Ajusta 'mi_proyecto.settings' al nombre de tu proyecto
# (el directorio que contiene tu archivo settings.py)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mi_proyecto.settings')

# Carga la configuración de Django
print("Cargando entorno de Django...")
django.setup()
print("¡Entorno cargado!")

# --- DESPUÉS de setup(), YA PUEDES IMPORTAR TU CÓDIGO ---

# 3. Importa las funciones o modelos que quieres probar
# (Asegúrate de que 'mi_app' y 'mi_archivo' sean correctos)

# from mi_app.mi_archivo import mi_funcion_a_probar
# from mi_app.models import MiModelo

# 4. Escribe el código que quieres ejecutar
def mi_prueba_principal():
    print("\nIniciando prueba...")
    
    # Aquí puedes llamar a tus funciones:
    # mi_funcion_a_probar()
    
    # O hacer consultas:
    # count = MiModelo.objects.count()
    # print(f"Hay {count} objetos en la base de datos.")
    
    print("Prueba finalizada.")

# 5. Ejecuta tu función de prueba
if __name__ == "__main__":
    mi_prueba_principal()
