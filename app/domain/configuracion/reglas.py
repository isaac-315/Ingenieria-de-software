class ErrorConfiguracion(Exception):
    def __init__(self, mensaje, estado=409):
        super().__init__(mensaje)
        self.estado = estado
