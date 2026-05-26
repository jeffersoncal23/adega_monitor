import time
import board
import busio
import adafruit_ahtx0

# Inicializa I2C
i2c = busio.I2C(board.SCL, board.SDA)

# Inicializa sensor
sensor = adafruit_ahtx0.AHTx0(i2c)

while True:
    temperatura = sensor.temperature
    umidade = sensor.relative_humidity

    print(f"Temperatura: {temperatura:.2f} °C")
    print(f"Umidade: {umidade:.2f} %")
    print("---------------------------")

    time.sleep(2)




