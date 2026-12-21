from xml.etree.ElementTree import ParseError, fromstring

from app.domain.ventas.facturacion import RespuestaSri, digito_modulo_11


class SriSimulado:
    """Sustituye al SRI: no se conecta a Internet y sus autorizaciones no tienen validez legal.

    El envío real requiere el certificado de firma electrónica del contribuyente, que la SDD 4.4
    deja como punto abierto. Para incorporarlo basta otro adaptador que cumpla SriGateway.
    """

    def enviar(self, clave_acceso: str, xml: str) -> RespuestaSri:
        try:
            clave_xml = fromstring(xml).findtext("infoTributaria/claveAcceso")
        except ParseError:
            return RespuestaSri(False, "SIMULACIÓN: el XML no es válido")
        if clave_xml != clave_acceso or digito_modulo_11(clave_acceso[:-1]) != clave_acceso[-1]:
            return RespuestaSri(False, "SIMULACIÓN: la clave de acceso no es válida")
        if clave_acceso[23] != "1":
            return RespuestaSri(False, "SIMULACIÓN: solo se admite el ambiente de pruebas")
        return RespuestaSri(True, "SIMULACIÓN: autorizado sin validez legal", clave_acceso)
