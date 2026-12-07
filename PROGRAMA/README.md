
# Proyecto ATD - Planificador para ir al cine

El usuario escribe su ciudad y el programa le dice el tiempo de hoy (AEMET), le deja elegir un cine (Sensacine), le enseña la cartelera y le recomienda sitios para comer cerca (Google Maps).

Está dividido en cliente (`main.py`) y servidor (`servidor.py`), que se comunican por sockets TCP.

## Cómo ejecutarlo
```
pip install -r requirements.txt
```
Copiar `env.example` como `.env` y poner las claves de AEMET y Google.

Después, en dos terminales:
```
python servidor.py
python main.py
```
