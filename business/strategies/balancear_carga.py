
from estrategia_optimizacion import EstrategiaOptimizacion

class BalancearCarga(EstrategiaOptimizacion):

    def optimizar(self, horarios):
        # Implementación del algoritmo para balancear la carga
        pass

    def calcular_score(self, horario):
        # Implementación del cálculo de score para balancear la carga
        pass

    def nombre(self) -> str:
        return "Balancear Carga"