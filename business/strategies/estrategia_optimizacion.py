from abc import ABC, abstractmethod
from typing import List # (Solo para type hints, buena práctica)

class EstrategiaOptimizacion(ABC):
    """
    Esta es la Interfaz Base (Clase Abstracta) para todas
    las estrategias de optimización de horarios.
    Define el "contrato" que toda estrategia concreta debe cumplir.
    """

    @abstractmethod
    def optimizar(self, horarios: List[dict]):
        """
        Aplica el algoritmo de optimización y retorna la lista
        de horarios ordenados según el criterio de esta estrategia.
        """
        # Poner "pass" aquí es la forma elegante de Python 
        # de decir "aquí no hago nada, es solo un molde".
        pass

    @abstractmethod
    def calcular_score(self, horario: dict):
        """
        Calcula una puntuación (ej. 0-100) para un único
        horario basado en el criterio de esta estrategia.
        """
        pass

    def nombre(self):
        """
        (Método opcional, como dicen tus notas)
        Retorna un nombre legible. No es abstracto,
        así que damos una implementación por defecto.
        Los hijos pueden sobreescribirlo si quieren.
        """
        return self.__class__.__name__