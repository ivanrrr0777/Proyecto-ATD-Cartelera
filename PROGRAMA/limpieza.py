# LIMPIEZA Y FILTRADO DE LOS DATOS
# Cada web escribe las cosas a su manera, asi que aqui lo dejamos todo igual
# antes de enseñarselo al usuario. Lo usa el servidor.

import pandas as pd


# ---------------- CARTELERA ----------------

def normalizar_idioma(texto):
    # En Sensacine sale "En V.O.S.E.", "En Versión Original subtitulada", "En Versión Española"...
    # Lo dejamos solo en VOSE o VE
    texto = texto.lower().replace(".", "")   # asi "V.O.S.E." queda como "vose"
    if "original" in texto or "vo" in texto:
        return "VOSE"
    if "espa" in texto or "versi" in texto:
        return "VE"
    return "Desconocido"


def limpiar_cartelera(df):
    if df.empty:
        return df

    df = df.copy()
    df["pelicula"] = df["pelicula"].str.strip()
    df["hora"] = df["hora"].str.strip()
    df["idioma"] = df["idioma"].apply(normalizar_idioma)

    # quitamos las horas que no tengan formato hh:mm (a veces el scraping pilla cosas raras)
    df = df[df["hora"].str.match(r"^\d\d:\d\d$")]

    # quitamos sesiones repetidas
    df = df.drop_duplicates()

    df = df.sort_values(["pelicula", "hora"])
    return df.reset_index(drop=True)


# ---------------- SITIOS PARA COMER ----------------

# Google da el precio asi, lo cambiamos por euros
PRECIOS = {
    "PRICE_LEVEL_FREE": "Gratis",
    "PRICE_LEVEL_INEXPENSIVE": "€",
    "PRICE_LEVEL_MODERATE": "€€",
    "PRICE_LEVEL_EXPENSIVE": "€€€",
    "PRICE_LEVEL_VERY_EXPENSIVE": "€€€€",
}


def limpiar_sitios(df):
    if df.empty:
        return df

    df = df.copy()
    df["precio"] = df["precio"].map(PRECIOS).fillna("¿?")

    # quitamos los sitios sin nota, con menos de 3.5 o con menos de 20 reseñas
    df = df.dropna(subset=["valoracion"])
    df["resenas"] = df["resenas"].fillna(0)
    df = df[(df["valoracion"] >= 3.5) & (df["resenas"] >= 20)]

    # Para ordenar no usamos solo la nota, porque un 5 con 3 reseñas no es mejor que un 4.6 con 1000.
    # Hacemos como si cada sitio tuviera 100 reseñas extra de 4 estrellas (media bayesiana):
    # si tiene pocas reseñas su nota se acerca a 4, y si tiene muchas se queda casi con la suya.
    df["puntuacion"] = (df["resenas"] * df["valoracion"] + 100 * 4) / (df["resenas"] + 100)

    df = df.sort_values("puntuacion", ascending=False)
    return df.reset_index(drop=True)
