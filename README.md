# AuraLink Backend (MQTT + Hugging Face LLM)

AuraLink is a smart IoT system that combines indoor sensor data, intelligent summarization, and AI-generated messages to support users in daily life.  
This repository contains the **backend** service for AuraLink, which:

- Subscribes to **MQTT** sensor readings from an ESP32 (temperature/humidity)
- Logs incoming readings
- Uses a **Hugging Face LLM** to generate a literature-style quote inspired by indoor conditions
- Connects to a **real email account** (Gmail/IMAP/Outlook) to summarize emails and detect urgency
- Publishes the quote + email summaries back to the ESP32 via **MQTT** for display (OLED/TFT) with priority cues (LED/display)

---

## Features

✅ MQTT subscribe/publish (ESP32 ↔ Backend)  
✅ Environment-aware “literature-style” quote generation (Hugging Face model)  
✅ Real email summarization (Gmail API / IMAP / Outlook API)  
✅ Urgency detection (e.g., high/medium/low) to drive LED/display cues  
✅ Modular structure (easy to extend with multi-agent, predictions, more sensors)

---

## Architecture Overview

**ESP32**
- Publishes: sensor readings (temperature, humidity) → MQTT topic  
- Subscribes: quote + email summaries + urgency → MQTT topic  
- Displays: OLED/TFT + RGB LED / backlight for priority

**Backend**
1. MQTT subscriber receives sensor readings  
2. Logger stores readings (file/DB)  
3. LLM module generates a quote from indoor context  
4. Email module fetches emails + summarizes + flags urgency  
5. MQTT publisher sends results to ESP32

---

## MQTT Topics (example)

> Update these to match your implementation.

- Sensor publish topic: `auralink/sensors`
- Device receive topic: `auralink/device/messages`

Payload examples:

### Sensor payload (ESP32 → Backend)
```json
{
  "device_id": "esp32-01",
  "temperature": 29.4,
  "humidity": 71.2,
  "timestamp": "2026-02-21T12:30:00Z"
}

Tech Stack

Python (backend)

MQTT client (e.g., paho-mqtt)

Hugging Face Transformers (LLM inference)

Email integration:

Gmail API (recommended) OR IMAP/Outlook API

Optional: LangChain (agent orchestration), database (SQLite/Postgres), Docker