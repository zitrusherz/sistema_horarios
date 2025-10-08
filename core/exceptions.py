from typing import Optional


class BaseApplicationError(Exception):
    """Excepción base de la aplicación"""
    def __init__(self, message: str, code: Optional[str] = None):
        self.message = message
        self.code = code or self.__class__.__name__
        super().__init__(self.message)


class RepositoryError(BaseApplicationError):
    """Error en operaciones de repository"""
    pass


class EntityNotFoundError(RepositoryError):
    """Entidad no encontrada en la base de datos"""
    pass


class ETLProcessError(BaseApplicationError):
    """Error en proceso ETL"""
    pass


class ConflictoHorarioException(BaseApplicationError):
    """Conflicto detectado en horarios"""
    pass


class SeccionNoEncontradaException(EntityNotFoundError):
    """Sección específica no encontrada"""
    pass