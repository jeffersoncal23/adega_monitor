import time
import json
from pathlib import Path

import board
import busio
import adafruit_ahtx0

from database import init_db, inserir_leitura

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"

def carregar_intervalo():
    try:
        with open(CONFIG_PATH, "r") as f:
            config = json.load(f)
        return int(config.get("intervalo_segundos", 60))
    except Exception:
        return 60

def main():
    init_db()

    i2c = busio.I2C(board.SCL, board.SDA)
    sensor = adafruit_ahtx0.AHTx0(i2c)

    while True:
        try:
            temperatura = round(sensor.temperature, 2)
            umidade = round(sensor.relative_humidity, 2)

            inserir_leitura(temperatura, umidade)

            print(f"Leitura: {temperatura} °C | {umidade} %")

        except Exception as e:
            print(f"Erro ao ler sensor: {e}")

        time.sleep(carregar_intervalo())

if __name__ == "__main__":
    main()
