"""Nodo IoT simulado: publica lecturas de ruido (dB) al broker MQTT EMQX cada 2 s.
El tópico y el formato JSON son el contrato con la aplicación (app.py)."""
import json
import os
import time

import paho.mqtt.client as mqtt

from core import simular_lectura

BROKER = os.getenv("MQTT_BROKER", "broker.emqx.io")
TOPIC = os.getenv("MQTT_TOPIC", "utp92st/jesusmaria/ruido/jm01")

c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.connect(BROKER, 1883, 60)
c.loop_start()
print(f"Publicando en {BROKER} -> {TOPIC}  (Ctrl+C para salir)")
t = 0
try:
    while True:
        msg = simular_lectura(t)
        c.publish(TOPIC, json.dumps(msg, ensure_ascii=False))
        print(msg)
        t += 1
        time.sleep(2)
except KeyboardInterrupt:
    c.loop_stop()
