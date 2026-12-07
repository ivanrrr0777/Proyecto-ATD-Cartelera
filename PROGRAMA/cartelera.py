import re
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0"}
BASE = "https://www.sensacine.com"
SEL_PELI = "h2 a[href*='/peliculas/pelicula-']"
HORA = re.compile(r"^\s*\d\d:\d\d")
IDIOMA = re.compile(r"En\s+(V\.?\s?O|Versi[oó]n)[^\n]*", re.I)
FORMATOS = ["IMAX", "4DX", "3D", "SCREENX", "DBOX", "DOLBY"]


def descargar(url, params=None):
    r = requests.get(url, params=params, headers=HEADERS)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")


# Obtener diccionario con los nombres de las provincias y sus URLs
def lista_provincias():
    soup = descargar(BASE + "/cines/")
    provincias = {}
    for a in soup.select("a[href*='/cines/provincias-']"):
        nombre = a.get_text().strip()
        provincias[nombre] = BASE + a["href"]
    return provincias


# Obtener diccionario con los nombres de los cines y sus códigos
def cines_de_provincia(entrada):
    provincias = lista_provincias()
    entrada = entrada.strip().lower()

    url = None
    for nombre_prov in provincias:
        if entrada in nombre_prov.lower():
            url = provincias[nombre_prov]
            break

    if url is None:
        print("Provincia no encontrada. Opciones:", list(provincias))
        return {}

    cines = {}
    pagina = 1

    # Los cines de una provincia están repartidos en varias páginas.
    # Pedimos cada una con el parámetro ?page=N hasta que no aparezcan cines nuevos.
    while True:
        soup = descargar(url, params={"page": pagina})
        nuevos = {}
        for h3 in soup.select("h3"):
            tarjeta = h3.parent
            while tarjeta is not None and tarjeta.name != "li":
                tarjeta = tarjeta.parent
            if tarjeta is None:
                continue

            codigo = re.search(r"\bE\d{4}\b", str(tarjeta))
            nombre_cine = h3.get_text().strip()

            if codigo is not None:
                nuevos[nombre_cine] = codigo.group()
            else:
                nuevos[nombre_cine] = None

        hay_nuevos = False
        for nombre_cine in nuevos:
            if nombre_cine not in cines:
                hay_nuevos = True
                break

        if not nuevos or not hay_nuevos:
            break

        cines.update(nuevos)
        pagina += 1

    return cines

# Obtener el contenedor HTML de una única sesión para saber su formato
# Se ha utilizado IA para subir por el árbol DOM contando horas (find_all con string)
# y para aislar el contenedor individual de cada sesión sin depender de clases CSS.
def bloque_de_sesion(texto):
    # Subimos por .parent mientras el contenedor solo tenga una hora
    bloque = texto.parent
    while (bloque.parent is not None
           and len(bloque.parent.find_all(string=HORA)) == 1
           and not bloque.parent.select(SEL_PELI)):
        bloque = bloque.parent
    return bloque


# Obtener el formato de proyección (2D, 3D, IMAX, etc.) de una sesión
def formato_de(bloque):
    html = str(bloque).upper()
    encontrados = [f for f in FORMATOS if f in html]
    if encontrados:
        return "/".join(encontrados)
    return "2D"


# Obtener todas las películas, idiomas, formatos y horarios de un cine concreto
def cartelera_de_cine(nombre, codigo):
    soup = descargar(f"{BASE}/cines/cine/{codigo}/")
    filas = []

    for h2 in soup.select("h2"):
        if not h2.select_one(SEL_PELI):
            continue
        pelicula = h2.get_text().strip()

        # Aislar la ficha de cada película y asociar cada cabecera de idioma con sus horas
        # Se ha utilizado IA para recorrer todos los nodos de texto en orden (find_all con string=True)
        # y mantener el estado del idioma activo sin depender de clases CSS específicas.
        tarjeta = h2
        while tarjeta.parent is not None and len(tarjeta.parent.select(SEL_PELI)) == 1:
            tarjeta = tarjeta.parent

        idioma = "?"
        for texto in tarjeta.find_all(string=True):
            m = IDIOMA.search(texto)
            if m:
                idioma = m.group().strip()
            elif HORA.match(texto):
                filas.append({
                    "cine": nombre,
                    "pelicula": pelicula,
                    "idioma": idioma,
                    "formato": formato_de(bloque_de_sesion(texto)),
                    "hora": texto.strip()[:5],
                })
    return filas


# Obtener una tabla con todas las sesiones de los cines filtrados de una provincia
def extraer_cartelera(provincia, filtro=""):
    cines = cines_de_provincia(provincia)
    print(f"{len(cines)} cines encontrados")
    filtro = filtro.strip().lower()
    filas = []

    for nombre, codigo in cines.items():
        if filtro in nombre.lower() and codigo:
            filas += cartelera_de_cine(nombre, codigo)
            time.sleep(1)  # Pausa de 1 segundo entre peticiones para no saturar el servidor

    return pd.DataFrame(filas).drop_duplicates()


if __name__ == "__main__":
    provincia = input("Provincia: ")
    filtro = input("Cine (vacío = todos): ")
    df = extraer_cartelera(provincia, filtro)

    if df.empty:
        print("No se encontraron sesiones.")
    else:
        df.to_csv("cartelera.csv", index=False)

        for cine in df["cine"].unique():
            print(f"\nCartelera de hoy en {cine}:")
            d_cine = df[df["cine"] == cine]
            for peli in d_cine["pelicula"].unique():
                print(f"  {peli}")
                d_peli = d_cine[d_cine["pelicula"] == peli]
                for (idioma, formato), d_ses in d_peli.groupby(["idioma", "formato"]):
                    print(f"     {idioma} | {formato}: {d_ses['hora'].tolist()}")