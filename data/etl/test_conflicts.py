# apps/data/etl/test_conflicts.py

import os
import sys
import django

# Configurar Django ANTES de importar modelos
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sistema_horarios.settings')
django.setup()

# AHORA sí importar
from conflict_calculator import ConflictCalculator

if __name__ == '__main__':
    calculator = ConflictCalculator()

    # Calcular SIN insertar en BD (solo para medir performance)
    dict_conflictos = calculator.calcular_todos(
        limpiar_existentes=False,  # No importa, no insertamos
        insertar_bd=False  # ← KEY: No insertar, solo calcular
    )

    # Ejemplos de uso del resultado
    print("\nEjemplos de resultados:")
    print("-" * 70)

    # Mostrar conflictos de las primeras 3 estructuras
    for estructura_id in list(dict_conflictos.keys())[:3]:
        conflictos = dict_conflictos[estructura_id]
        print(f"Estructura {estructura_id}: {len(conflictos) - 1} conflictos")
        print(f"  IDs: {conflictos[:10]}...")