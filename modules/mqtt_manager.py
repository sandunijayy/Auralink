import os
import json
import paho.mqtt.client as mqtt

MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.hivemq.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
SENSOR_TOPIC = os.getenv("MQTT_SENSOR_TOPIC", "home/sensors/data")
QUOTE_TOPIC = os.getenv("MQTT_QUOTE_TOPIC", "home/quotes/generated")
SUMMARY_TOPIC = os.getenv("MQTT_SUMMARY_TOPIC", "home/emails/summaries")

def start_mqtt(generate_quote_fn, summarize_emails_fn=None):
    client = mqtt.Client()

    def on_connect(c, userdata, flags, rc):
        print("MQTT connected, rc=", rc)
        c.subscribe(SENSOR_TOPIC)
        if summarize_emails_fn:
            c.subscribe("home/emails/request")

    def on_message(c, userdata, msg):
        topic = msg.topic
        payload = msg.payload.decode()
        if topic == SENSOR_TOPIC:
            try:
                d = json.loads(payload)
                temp = float(d.get("temp",0))
                humidity = float(d.get("humidity",0))
                gas = float(d.get("gas",0))
                quote = generate_quote_fn(temp, humidity, gas)
                c.publish(QUOTE_TOPIC, quote)
                print("Published quote:", quote)
            except Exception as e:
                print("Error processing sensor payload:", e)
        elif topic == "home/emails/request" and summarize_emails_fn:
            summary = summarize_emails_fn()
            c.publish(SUMMARY_TOPIC, summary)
            print("Published summary:", summary)

    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.loop_forever()
