import os
from base64 import urlsafe_b64encode

# Clave ficticia de 32 bytes: solo cifra los datos de prueba en memoria.
os.environ.setdefault(
    "CLAVE_DATOS_PERSONALES", urlsafe_b64encode(b"clave-ficticia-para-las-pruebas!").decode()
)
