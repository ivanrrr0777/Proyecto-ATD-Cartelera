# Proyecto ATD - Planificador para ir al cine

## Qué hace
El usuario pone su ciudad y el programa:
1. Le dice el tiempo que hace hoy (API de AEMET).
2. Le enseña los cines de esa ciudad en una lista para que elija uno (scraping de Sensacine).
3. Le enseña la cartelera de hoy de ese cine: películas, idioma (VE o VOSE), formato y horas (scraping de Sensacine).
4. Le recomienda sitios para comer cerca del cine (API de Google Places).

Al final se guarda la cartelera y los sitios en la carpeta `datos/` en CSV.

## Ficheros
- `main.py`: el cliente, es lo que ejecuta el usuario. Pregunta las cosas y enseña los resultados.
- `servidor.py`: el servidor. Recibe lo que pide el cliente y saca los datos.
- `tiempo.py`: consulta la predicción de AEMET.
- `cartelera.py`: hace el scraping de Sensacine (cines y cartelera).
- `sitios.py`: busca restaurantes, bares y cafeterías cerca del cine con Google.
- `limpieza.py`: limpia y filtra los datos antes de enseñarlos.

## Cómo funciona con sockets
Hemos separado el programa en cliente y servidor, que se comunican con un socket TCP como en la
práctica 8. El cliente (`main.py`) no llama a ninguna API, todo se lo pide al servidor.

Cada vez que el cliente necesita algo:
1. Se conecta al servidor (`localhost`, puerto `10000`).
2. Le manda un texto con la petición separada por `;` (como el `ENVIAR;destino;mensaje` de la práctica).
3. El servidor llama al módulo que toca y le contesta con los datos pasados a JSON.
4. El servidor cierra la conexión.

Las peticiones que hay son:

| Petición | Qué hace el servidor |
|---|---|
| `TIEMPO;ciudad` | llama a `tiempo.py` |
| `CINES;ciudad` | llama a `cartelera.py` para sacar la lista de cines |
| `CARTELERA;cine;codigo` | llama a `cartelera.py` y luego a `limpieza.py` |
| `SITIOS;cine;ciudad` | llama a `sitios.py` y luego a `limpieza.py` |

Por ejemplo:
```
cliente  -> TIEMPO;Valencia
servidor -> {"ok": true, "datos": {"municipio": "València", "temp_min": 8, "temp_max": 17, ...}}
```
Si algo falla (por ejemplo AEMET no responde) el servidor contesta `{"ok": false, "error": "..."}`,
el cliente lo avisa y sigue con lo demás.

Un problema que tuvimos es que la cartelera ocupa más de 4096 bytes y con un solo `recv` llegaba
cortada, por eso en el cliente hacemos `recv` en un bucle hasta que el servidor cierra.

El servidor también se puede probar sin el cliente con `telnet localhost 10000` y escribiendo `TIEMPO;Valencia`.

## Flujo del programa
```
USUARIO           main.py (cliente)                     servidor.py
pone ciudad  -->  TIEMPO;ciudad          ------------>  tiempo.py
                  enseña el tiempo       <------------
                  CINES;ciudad           ------------>  cartelera.py
elige cine   <--> enseña lista de cines  <------------
                  CARTELERA;cine;codigo  ------------>  cartelera.py + limpieza.py
                  enseña la cartelera    <------------
                  SITIOS;cine;ciudad     ------------>  sitios.py + limpieza.py
                  enseña los sitios      <------------
                  guarda los CSV en datos/
```
Cada paso usa lo que sale del anterior: con la ciudad sacamos los cines, con el cine elegido
sacamos su código para la cartelera, y con el nombre del cine buscamos los sitios cercanos.

## Limpieza de los datos
- Cartelera: los idiomas vienen escritos de muchas formas ("En V.O.S.E.", "En Versión Original"...)
  y los dejamos en `VOSE` o `VE`. También quitamos horas mal leídas y sesiones repetidas.
- Sitios: pasamos el precio de Google a euros (`PRICE_LEVEL_MODERATE` -> `€€`) y quitamos los sitios
  con menos de 3,5 estrellas o menos de 20 reseñas. Para ordenarlos usamos una media bayesiana, para
  que un sitio con 5 estrellas y 3 reseñas no salga por encima de uno con 4,6 y 1000 reseñas.

## Cómo ejecutarlo (Windows)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```
En el `.env` hay que poner las claves de AEMET y Google. Luego, en dos terminales:
```powershell
python servidor.py    # terminal 1
python main.py        # terminal 2
```
Si el servidor está en otro ordenador hay que cambiar `SERVIDOR = "localhost"` en `main.py` por su IP.
