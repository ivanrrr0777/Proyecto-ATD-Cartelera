import json
import os
import unicodedata
from datetime import date

import requests
from dotenv import load_dotenv

load_dotenv()

URL = "https://opendata.aemet.es/opendata/api"

# ciudades comunes, así nos ahorramos una petición
CODIGOS = {
    "madrid": "28079", "barcelona": "08019", "valencia": "46250", "sevilla": "41091",
    "zaragoza": "50297", "malaga": "29067", "murcia": "30030", "palma": "07040",
    "bilbao": "48020", "alicante": "03014", "cordoba": "14021", "valladolid": "47186",
    "vigo": "36057", "gijon": "33024", "granada": "18087", "a coruna": "15030",
}


def quitar_tildes(texto):
    texto = unicodedata.normalize("NFD", texto.lower().strip())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def arreglar_texto(x):
    # a veces llega mal codificado (ValÃ¨ncia), esto lo arregla
    if isinstance(x, str):
        try:
            return x.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return x
    if isinstance(x, list):
        return [arreglar_texto(i) for i in x]
    if isinstance(x, dict):
        return {k: arreglar_texto(v) for k, v in x.items()}
    return x


def leer_json(contenido):
    # AEMET unas veces manda utf-8 y otras latin-1
    try:
        datos = json.loads(contenido.decode("utf-8"))
    except UnicodeDecodeError:
        datos = json.loads(contenido.decode("latin-1"))
    return arreglar_texto(datos)


def pedir(endpoint):
    clave = os.environ.get("AEMET_API_KEY")
    if not clave:
        raise RuntimeError("Falta la clave de AEMET. Añádela al fichero .env: AEMET_API_KEY=tu_clave")

    r = requests.get(URL + endpoint, headers={"api_key": clave, "Accept": "application/json"}, timeout=15)
    r.raise_for_status()
    resp = r.json()
    if resp.get("estado") != 200:
        raise RuntimeError(f"AEMET respondió {resp.get('estado')}: {resp.get('descripcion')}")

    # la primera respuesta solo trae la url donde están los datos
    d = requests.get(resp["datos"], timeout=15)
    d.raise_for_status()
    return leer_json(d.content)


def codigo_ine(ciudad):
    nombre = quitar_tildes(ciudad)
    if nombre in CODIGOS:
        return CODIGOS[nombre]
    for m in pedir("/maestro/municipios"):
        if quitar_tildes(m.get("nombre", "")) == nombre:
            return m["id"].replace("id", "")  # viene como "id28079"
    return None


def del_dia(lista, clave):
    # coge el periodo 00-24; si hoy no lo tiene, la primera entrada con valor
    con_valor = [x for x in (lista or []) if x.get(clave) not in (None, "")]
    for x in con_valor:
        if x.get("periodo") == "00-24":
            return x
    return con_valor[0] if con_valor else {}


def valor(item, clave):
    v = item.get(clave)
    return v if v not in (None, "") else "sin dato"


def prediccion(codigo):
    datos = pedir(f"/prediccion/especifica/municipio/diaria/{codigo}")[0]
    dias = []
    for dia in datos["prediccion"]["dia"]:
        temp = dia.get("temperatura", {})
        cielo = del_dia(dia.get("estadoCielo"), "descripcion")
        lluvia = del_dia(dia.get("probPrecipitacion"), "value")
        viento = del_dia(dia.get("viento"), "direccion")
        dias.append({
            "municipio": datos["nombre"],
            "fecha": dia["fecha"][:10],
            "temp_max": temp.get("maxima"),
            "temp_min": temp.get("minima"),
            "cielo": valor(cielo, "descripcion"),
            "prob_lluvia": valor(lluvia, "value"),
            "viento_dir": valor(viento, "direccion"),
            "viento_kmh": valor(viento, "velocidad"),
        })
    return dias


def tiempo_hoy(ciudad):
    codigo = codigo_ine(ciudad)
    if not codigo:
        return None
    dias = prediccion(codigo)
    hoy = date.today().isoformat()
    return next((d for d in dias if d["fecha"] == hoy), dias[0] if dias else None)


if __name__ == "__main__":
    print(tiempo_hoy(input("Ciudad: ")))
