import json
import os
import pandas as pd
import requests
from dotenv import load_dotenv

# Cargamos la clave de Google desde el archivo .env
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")

RADIO_METROS = 500.0
TIPOS_INTERES = ["restaurant", "bar", "cafe"]


def obtener_coordenadas_cine(texto_busqueda):
    """Busca el cine por texto y devuelve su nombre oficial, ID y coordenadas."""
    if not API_KEY:
        print("Error: no se ha encontrado GOOGLE_API_KEY en el archivo .env")
        return None

    url = "https://places.googleapis.com/v1/places:searchText"
    # Esta parte esta guiada por la IA
    cabeceras = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": "places.id,places.displayName,places.location",
    }
    datos = {
        "textQuery": texto_busqueda,
        "languageCode": "es"
    }

    try:
        respuesta = requests.post(url, headers=cabeceras, data=json.dumps(datos), timeout=15)
        respuesta.raise_for_status()
        resultado = respuesta.json()
    except requests.exceptions.RequestException as e:
        print(f"Error al conectar con Google Places ({texto_busqueda}): {e}")
        return None

    lugares = resultado.get("places", [])
    if not lugares:
        print(f"No se encontraron resultados para '{texto_busqueda}'")
        return None

    cine = lugares[0]
    nombre = texto_busqueda
    if "displayName" in cine and "text" in cine["displayName"]:
        nombre = cine["displayName"]["text"]

    return {
        "nombre_oficial": nombre,
        "place_id_cine": cine.get("id"),
        "lat": cine["location"]["latitude"],
        "lng": cine["location"]["longitude"],
    }


def buscar_sitios_cercanos(lat, lng, tipo, radio=RADIO_METROS):
    """Devuelve una lista de sitios de un tipo concreto alrededor de unas coordenadas."""
    url = "https://places.googleapis.com/v1/places:searchNearby"
    # Esta parte tambien esta guiada por la IA
    cabeceras = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": (
            "places.id,places.displayName,places.formattedAddress,"
            "places.rating,places.userRatingCount,places.priceLevel,places.types"
        ),
    }
    datos = {
        "includedTypes": [tipo],
        "maxResultCount": 20,
        "languageCode": "es",
        "locationRestriction": {
            "circle": {
                "center": {"latitude": lat, "longitude": lng},
                "radius": float(radio)
            }
        }
    }

    try:
        respuesta = requests.post(url, headers=cabeceras, data=json.dumps(datos), timeout=15)
        respuesta.raise_for_status()
        resultado = respuesta.json()
        return resultado.get("places", [])
    except requests.exceptions.RequestException as e:
        print(f"Error buscando sitios de tipo '{tipo}': {e}")
        return []


def sitios_cerca_de(nombre_cine, ciudad, tipos=TIPOS_INTERES):
    """Función principal que devuelve un DataFrame con los locales cercanos al cine."""
    # Añadimos la ciudad para evitar ambigüedades si hay varios cines con el mismo nombre
    info_cine = obtener_coordenadas_cine(f"{nombre_cine}, {ciudad}")
    if info_cine is None:
        return pd.DataFrame()

    lista_sitios = []

    for tipo in tipos:
        sitios = buscar_sitios_cercanos(info_cine["lat"], info_cine["lng"], tipo)
        for s in sitios:
            # Evitamos incluir el propio cine si aparece en los resultados
            if s.get("id") == info_cine["place_id_cine"]:
                continue

            nombre_local = ""
            if "displayName" in s and "text" in s["displayName"]:
                nombre_local = s["displayName"]["text"]

            lista_sitios.append({
                "place_id": s.get("id"),
                "cine": info_cine["nombre_oficial"],
                "categoria": tipo,
                "nombre": nombre_local,
                "valoracion": s.get("rating"),
                "resenas": s.get("userRatingCount"),
                "precio": s.get("priceLevel"),
                "direccion": s.get("formattedAddress"),
                "etiquetas": ", ".join(s.get("types", [])),
            })

    if not lista_sitios:
        return pd.DataFrame()

    df = pd.DataFrame(lista_sitios)
    # Un mismo local puede ser 'bar' y 'restaurant', así que eliminamos duplicados por su ID
    df = df.drop_duplicates(subset=["place_id"])
    df = df.drop(columns=["place_id"])

    return df


if __name__ == "__main__":
    cine_prueba = input("Cine: ")
    ciudad_prueba = input("Ciudad: ")
    df_sitios = sitios_cerca_de(cine_prueba, ciudad_prueba)
    print(df_sitios.head(10))