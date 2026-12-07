# SERVIDOR del proyecto (sockets TCP)
# Está hecho a partir del servidor TCP de la práctica 8 de sockets.
# El servidor es el que saca los datos (AEMET, Sensacine y Google), el cliente (main.py)
# solo se los pide y los enseña. Por eso las claves del .env solo las necesita el servidor.
#
# Las peticiones son texto separado por ; como en la práctica (ENVIAR;destino;mensaje):
#   TIEMPO;ciudad
#   CINES;ciudad
#   CARTELERA;nombre_cine;codigo_cine
#   SITIOS;nombre_cine;ciudad
# y el servidor contesta con los datos pasados a texto JSON.
#
# Para probarlo sin el cliente: telnet localhost 10000  y escribir por ejemplo TIEMPO;Valencia

import json
from socket import *

import pandas as pd
from dotenv import load_dotenv

load_dotenv()  # para leer las claves del .env

import cartelera
import limpieza
import sitios
import tiempo

PUERTO = 10000


def df_a_lista(df):
    # Pasamos el DataFrame a una lista de diccionarios para poder mandarlo con json.
    # Lo hacemos con to_json porque si no los NaN y los numeros de numpy daban error
    if df is None or df.empty:
        return []
    return json.loads(df.to_json(orient="records", force_ascii=False))


def atender(partes):
    # partes es la peticion ya separada por ; -> por ejemplo ["CINES", "Valencia"]
    accion = partes[0].upper()

    if accion == "TIEMPO":
        return tiempo.tiempo_hoy(partes[1])

    if accion == "CINES":
        cines = cartelera.cines_de_provincia(partes[1])
        # quitamos los cines sin codigo porque luego no se puede sacar su cartelera
        return [[nombre, codigo] for nombre, codigo in cines.items() if codigo]

    if accion == "CARTELERA":
        filas = cartelera.cartelera_de_cine(partes[1], partes[2])
        df = pd.DataFrame(filas, columns=["cine", "pelicula", "idioma", "formato", "hora"])
        return df_a_lista(limpieza.limpiar_cartelera(df))

    if accion == "SITIOS":
        df = sitios.sitios_cerca_de(partes[1], partes[2])
        return df_a_lista(limpieza.limpiar_sitios(df))

    raise ValueError("Peticion desconocida: " + accion)


# Esto es igual que en la practica: crear socket, bind, listen y esperar clientes
socket_servidor = socket(AF_INET, SOCK_STREAM)
socket_servidor.bind(('', PUERTO))
socket_servidor.listen()
print("Servidor escuchando en el puerto", PUERTO, "...")

try:
    while True:
        # se queda parado aqui hasta que se conecta alguien
        (socket_conexion, direccion) = socket_servidor.accept()
        recibido = socket_conexion.recv(4096)
        recibido = recibido.decode()
        recibido = recibido.rstrip('\r\n')  # esto es por si lo probamos con telnet
        print(direccion, "->", recibido)

        # si algo falla (por ejemplo AEMET no responde) no queremos que se caiga el servidor,
        # asi que le mandamos el error al cliente y ya decide el que hacer
        try:
            respuesta = {"ok": True, "datos": atender(recibido.split(";"))}
        except Exception as e:
            respuesta = {"ok": False, "error": str(e)}

        socket_conexion.sendall(json.dumps(respuesta, ensure_ascii=False).encode())
        socket_conexion.close()
except KeyboardInterrupt:
    # al darle a Ctrl+C
    print("\nServidor apagado.")
    socket_servidor.close()
