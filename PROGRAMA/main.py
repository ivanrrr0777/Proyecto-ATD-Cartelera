# PROYECTO ATD - Planificador de una tarde de cine
# Este es el CLIENTE: pregunta al usuario y le pide los datos al servidor (servidor.py) por sockets.
#
# Pasos:
#   1. el usuario escribe la ciudad
#   2. TIEMPO;ciudad          -> tiempo de hoy (AEMET)
#   3. CINES;ciudad           -> lista de cines de la ciudad (Sensacine)
#   4. el usuario elige un cine por numero
#   5. CARTELERA;cine;codigo  -> peliculas y horarios de ese cine (Sensacine)
#   6. SITIOS;cine;ciudad     -> sitios para comer cerca del cine (Google Maps)
#   Al final se guarda todo en la carpeta datos/
#
# Para ejecutarlo hay que tener primero el servidor abierto en otra terminal:
#   python servidor.py
#   python main.py

import json
from pathlib import Path
from socket import *

import pandas as pd

CARPETA = Path("datos")
SERVIDOR = "localhost"   # si el servidor esta en otro ordenador aqui va su IP
PUERTO = 10000
RADIO_METROS = 500       # el radio que usa sitios.py, lo ponemos aqui solo para el print


def pedir(*partes):
    # Le manda al servidor algo tipo "CINES;Valencia" y devuelve lo que contesta.
    # Abrimos una conexion nueva para cada peticion, como en la practica.
    socket_cliente = socket(AF_INET, SOCK_STREAM)
    socket_cliente.connect((SERVIDOR, PUERTO))
    socket_cliente.send(";".join(partes).encode())

    # Con un solo recv(4096) la cartelera se cortaba porque ocupa mas,
    # asi que vamos leyendo hasta que el servidor cierra (recv devuelve vacio)
    recibido = b""
    while True:
        trozo = socket_cliente.recv(4096)
        if not trozo:
            break
        recibido += trozo
    socket_cliente.close()

    # el servidor manda texto json, lo pasamos otra vez a diccionario/lista
    respuesta = json.loads(recibido.decode())
    if not respuesta["ok"]:
        raise RuntimeError(respuesta["error"])
    return respuesta["datos"]


def pedir_numero(mensaje, maximo):
    """Repite la pregunta hasta que el usuario escriba un número válido (validar la entrada)."""
    while True:
        texto = input(mensaje).strip()
        if texto.isdigit() and 1 <= int(texto) <= maximo:
            return int(texto)
        print(f"  Escribe un número entre 1 y {maximo}.")


def mostrar_tiempo(ciudad):
    try:
        t = pedir("TIEMPO", ciudad)
    except RuntimeError as e:  # si AEMET falla, el programa sigue: el tiempo es un extra
        print(f"  (No se pudo consultar el tiempo: {e})")
        return None
    if not t:
        print("  (AEMET no reconoce esa ciudad, seguimos sin el tiempo)")
        return None
    print(f"\n  Tiempo hoy en {t['municipio']}: {t['temp_min']}–{t['temp_max']} °C, "
          f"{t['cielo']}, lluvia {t['prob_lluvia']} %")
    if str(t["prob_lluvia"]).isdigit() and int(t["prob_lluvia"]) >= 50:
        print("  ¡Coge paraguas!")
    return t


def elegir_cine(ciudad):
    cines = dict(pedir("CINES", ciudad))                   # lo pasamos a diccionario {nombre: codigo}
    if not cines:
        return None, None

    # Si hay muchos (Madrid, Barcelona...), dejamos filtrar por parte del nombre
    if len(cines) > 15:
        filtro = input(f"\nHay {len(cines)} cines. Escribe parte del nombre para filtrar "
                       "(Intro = ver todos): ").strip().lower()
        filtrados = {n: c for n, c in cines.items() if filtro in n.lower()}
        cines = filtrados or cines

    nombres = list(cines)
    print()
    for i, n in enumerate(nombres, 1):
        print(f"  {i:>2}. {n}")
    elegido = nombres[pedir_numero("\nElige el número del cine: ", len(nombres)) - 1]
    return elegido, cines[elegido]


def mostrar_cartelera(nombre, codigo):
    df = pd.DataFrame(pedir("CARTELERA", nombre, codigo))   # la limpieza ya la hace el servidor
    if df.empty:
        print("\n  Este cine no tiene sesiones publicadas para hoy.")
        return df
    print(f"\n  CARTELERA DE HOY - {nombre}")
    for peli, d in df.groupby("pelicula", sort=False):
        print(f"  • {peli}")
        for (idioma, formato), s in d.groupby(["idioma", "formato"], sort=False):
            print(f"      {idioma} {formato}: {', '.join(s['hora'])}")
    return df


def mostrar_sitios(nombre, ciudad):
    try:
        df = pd.DataFrame(pedir("SITIOS", nombre, ciudad))  # tambien vienen ya filtrados
    except RuntimeError as e:
        print(f"  (No se pudo consultar Google Maps: {e})")
        return None
    if df.empty:
        print("\n  No se encontraron sitios bien valorados cerca del cine.")
        return df
    print(f"\n  DÓNDE COMER CERCA (mejor valorados, radio {RADIO_METROS} m)")
    for _, s in df.head(10).iterrows():
        print(f"  • {s['nombre']:<35} {s['valoracion']}★ ({int(s['resenas'])}) {s['precio']:<5} "
              f"[{s['categoria']}]")
    return df


def main():
    CARPETA.mkdir(exist_ok=True)
    print("=== PLANIFICADOR DE CINE ===")
    ciudad = input("¿En qué ciudad estás? ").strip()

    mostrar_tiempo(ciudad)

    nombre, codigo = elegir_cine(ciudad)
    if not nombre:
        print("No se encontraron cines en esa ciudad.")
        return

    df_cartelera = mostrar_cartelera(nombre, codigo)
    df_sitios = mostrar_sitios(nombre, ciudad)

    # Guardar lo que ha visto el usuario (sirve para la memoria y para depurar)
    if not df_cartelera.empty:
        df_cartelera.to_csv(CARPETA / "cartelera.csv", index=False, encoding="utf-8-sig")
    if df_sitios is not None and not df_sitios.empty:
        df_sitios.to_csv(CARPETA / "sitios.csv", index=False, encoding="utf-8-sig")
    print(f"\nDatos guardados en la carpeta '{CARPETA}/'. ¡Disfruta de la peli!")


if __name__ == "__main__":
    try:
        main()
    except ConnectionRefusedError:  # pasa si el servidor no esta encendido
        print("\nNo se puede conectar con el servidor. Arráncalo antes en otra terminal: python servidor.py")
