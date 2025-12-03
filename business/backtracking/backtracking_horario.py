class BacktrackingHorario:

    def __init__(self, opciones: list, conflictos: dict):
        self.opciones = opciones
        self.conflictos = conflictos
        self.soluciones = []
    def _ordenar_soluciones(self, criterio: bool = True):

        self.soluciones.sort(key=len, reverse = criterio)


    def buscar_soluciones(self):

        self.soluciones = []

        self._backtrack(0, [], set())
        self._ordenar_soluciones()
        return self.soluciones

    def _backtrack(self, etapa: int, horario_actual: list, conflictos_acumulados: set):

        hasta = len(self.opciones)

        if etapa == hasta:
            self._guardar_solucion(horario_actual)
            return

        secciones = self.opciones[etapa]
        for seccion in secciones:

            cod_seccion = seccion[0]
            id_estructura = seccion[1]

            if id_estructura not in conflictos_acumulados and cod_seccion not in horario_actual:
                nuevo_conflictos_acumulados = conflictos_acumulados.union(self.conflictos.get(id_estructura))
                nuevo_horario =horario_actual + [cod_seccion]

                self._backtrack(etapa + 1 , nuevo_horario, nuevo_conflictos_acumulados)

        self._backtrack(etapa + 1, horario_actual, conflictos_acumulados)


    def _guardar_solucion(self, horario_terminado: list):
        copia = horario_terminado.copy()
        self.soluciones.append(copia)



