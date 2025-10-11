import os
import sys
import django

# --- PASO 1: CONFIGURAR EL ENTORNO DE DJANGO ---
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sistema_horarios.settings') # Ya lo cambiaste, ¡perfecto!
django.setup()

# --- PASO 2: IMPORTAR TUS MODELOS ---
from data.models import Seccion

# --- CLASES DE REPOSITORIO ---
class BaseRepository:
    """Clase base de la que tu repositorio hereda."""
    pass

class SeccionRepository(BaseRepository):
    """Repositorio para gestionar las operaciones del modelo Seccion."""
    model = Seccion

    def obtener_con_horario(self, plan_asignatura_id):
        """Obtiene las secciones para un plan de asignatura específico."""
        query = self.model.objects.filter(plan_asignatura_id=plan_asignatura_id)
        return query

# --- PASO 3: EJECUTAR LA LÓGICA ---
if __name__ == "__main__":
    print("🚀 Ejecutando el script de prueba para SeccionRepository...")

    repo = SeccionRepository()
    id_plan_asignatura_a_buscar = 1
    hasta_id = 10

    for id in range(id_plan_asignatura_a_buscar, hasta_id + 1):
        print(f"\nBuscando secciones para el Plan de Asignatura con ID: {id}")
        secciones_encontradas = repo.obtener_con_horario(id)

        print(f"\nConsulta generada (SQL): {secciones_encontradas.query}")

        print("\nResultados encontrados:")
        if secciones_encontradas.exists():
            for seccion in secciones_encontradas:
                # ✅ ¡AQUÍ ESTÁ LA MAGIA!
                # Simplemente imprimimos el objeto. Django llamará automáticamente
                # al método __str__ que acabamos de crear.
                print(seccion)
                print("-" * 30)  # Separador para que sea más fácil de leer
        else:
            print("  No se encontraron secciones para ese plan de asignatura.")

