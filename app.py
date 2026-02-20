from flask import Flask, jsonify
import paho.mqtt.client as mqtt
import json
import threading
import time
import os
import pickle
import base64
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from bs4 import BeautifulSoup
import random
from datetime import datetime
from transformers import pipeline




# Flask App
app = Flask(__name__)

# ---------------- MQTT CONFIG ----------------
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
SENSOR_TOPIC = "iot/sensor/data"
QUOTE_TOPIC = "iot/quotes/display"
EMAIL_TOPIC = "auralink/backend/emails"
GAS_TOPIC = "iot/gas/data"

# ---------------- Gmail API CONFIG ----------------
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
CREDENTIALS_FILE = 'credentials.json'
TOKEN_FILE = 'token.pickle'

# ---------------- Hugging Face LLM Setup ----------------
print("Loading Flan-T5-Small model locally... (takes ~30s first time, ~150MB)")
try:
    llm = pipeline(
        "text2text-generation",
        model="google/flan-t5-small",
        max_length=100,  # Reduced for concise output
        temperature=1.5,
        top_p=0.9,
        do_sample=True,
        truncation=True
    )
    print("Model loaded! Ready for varied, input-based generation.")
except Exception as e:
    print(f"Model loading failed: {str(e)}")
    raise

# Directive prompt for T5
PROMPT_TEMPLATE = "Write a short poetic quote (100 chars max) for a room at {temp}°C, {humidity}% humidity, {gas} ppm gas. Use vivid imagery, set a mood, suggest an action."

# ---------------- MQTT Setup ----------------
mqtt_publisher = mqtt.Client()

def setup_mqtt():
    def on_connect(client, userdata, flags, rc):
        print("✅ MQTT Publisher Connected")
    mqtt_publisher.on_connect = on_connect
    mqtt_publisher.connect(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_publisher.loop_start()

# ---------------- Sensor Data Storage ----------------
latest_sensor = {"temperature": 0.0, "humidity": 0.0}
latest_gas_data = {"gas_value": 0, "gas_alert": False, "gas_level": 0}

# ---------------- MQTT Subscriber for Sensor Data ----------------
def start_mqtt_subscriber():
    client = mqtt.Client()

    def on_connect(c, userdata, flags, rc):
        print("✅ MQTT Subscriber Connected")
        c.subscribe(SENSOR_TOPIC)
        c.subscribe(GAS_TOPIC)
        print(f"   ✅ Subscribed to: {SENSOR_TOPIC}")
        print(f"   ✅ Subscribed to: {GAS_TOPIC}")

    def on_message(c, userdata, msg):
        try:
            topic = msg.topic
            payload = json.loads(msg.payload.decode())
            
            if topic == SENSOR_TOPIC:
                temp = float(payload.get("temperature", latest_sensor["temperature"]))
                hum = float(payload.get("humidity", latest_sensor["humidity"]))
                latest_sensor["temperature"] = temp
                latest_sensor["humidity"] = hum

                print(f"📊 Received sensor data - Temp: {temp}°C, Hum: {hum}%")
                
                # Generate poetic quote using LLM
                try:
                    timestamp = datetime.now().isoformat()
                    formatted_prompt = PROMPT_TEMPLATE.format(temp=temp, humidity=hum, gas=latest_gas_data["gas_value"])
                    print(f"[{timestamp}] Formatted Prompt: {formatted_prompt}")
                    
                    # Generate quote with error handling
                    result = llm(formatted_prompt, max_length=100, num_return_sequences=1)
                    quote = result[0]['generated_text'] if result and isinstance(result, list) and len(result) > 0 else ""
                    # Clean output: remove prompt fragments
                    for keyword in ["Write a short poetic quote", "100 chars max", "vivid imagery", "set a mood", "suggest an action", "room at", "humidity", "ppm gas"]:
                        quote = quote.replace(keyword, "").strip()
                    print(f"[{timestamp}] Raw LLM Output: {quote}")
                    
                    # Fallback if model returns invalid or non-poetic output
                    if not quote.strip() or any(keyword.lower() in quote.lower() for keyword in ["write", "quote", "chars", "imagery", "mood", "action", "room", "humidity", "ppm", "describe", "i don't know"]):
                        print(f"[{timestamp}] Warning: Model returned invalid output, using fallback.")
                        quote = f"Warm glow, moist air, calm breeze. Serene mood. Sip water."
                    
                    quote = quote.strip()[:100]  # Ensure <100 chars
                    print("Generated new quote successfully!")
                    
                    # Determine face based on conditions
                    if temp > 30:
                        face = "HOT"
                    elif temp < 15:
                        face = "COLD"
                    elif hum > 70:
                        face = "HUMID"
                    else:
                        face = "NORMAL"
                    
                    quote_data = {
                        "temperature": temp,
                        "humidity": hum,
                        "quote": quote,
                        "face": face
                    }
                    mqtt_publisher.publish(QUOTE_TOPIC, json.dumps(quote_data))
                    print(f"📤 Sent quote to ESP32: {quote}")
                
                except Exception as e:
                    print(f"[{timestamp}] Quote Generation Error: {str(e)}")
                    quote = f"Warm glow, moist air, calm breeze. Serene mood. Sip water."
                    face = "NORMAL"
                    quote_data = {
                        "temperature": temp,
                        "humidity": hum,
                        "quote": quote,
                        "face": face
                    }
                    mqtt_publisher.publish(QUOTE_TOPIC, json.dumps(quote_data))
                    print(f"📤 Sent fallback quote to ESP32: {quote}")

            elif topic == GAS_TOPIC:
                gas_value = int(payload.get("gas_value", 0))
                gas_alert = bool(payload.get("gas_alert", False))
                gas_level = int(payload.get("gas_level", 0))
                
                latest_gas_data["gas_value"] = gas_value
                latest_gas_data["gas_alert"] = gas_alert
                latest_gas_data["gas_level"] = gas_level
                
                alert_status = "🚨 GAS ALERT!" if gas_alert else "Normal"
                print(f"🔥 Gas Sensor Data - Value: {gas_value} | Level: {gas_level}% | Status: {alert_status}")

        except Exception as e:
            print(f"❌ Error processing MQTT message: {e}")

    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.loop_start()

# ---------------- Gmail Service Setup ----------------
#gmail summarization model
summarizer = pipeline("summarization", model="facebook/bart-large-cnn")

def get_gmail_service():
    """Get Gmail service with authentication"""
    creds = None
    print("🔐 Setting up Gmail authentication...")
    
    if os.path.exists(TOKEN_FILE):
        print("📁 Loading existing token...")
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)
        print("✅ Token loaded successfully")
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("🔄 Refreshing expired token...")
            try:
                creds.refresh(Request())
                print("✅ Token refreshed successfully")
            except Exception as e:
                print(f"❌ Token refresh failed: {e}")
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                creds = flow.run_local_server(port=0)
        else:
            print("🔑 Starting OAuth authentication...")
            print("⚠ A browser window will open for Google authentication")
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
            print("✅ Authentication completed successfully")
        
        print("💾 Saving token for future use...")
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
        print("✅ Token saved successfully")
    
    try:
        service = build('gmail', 'v1', credentials=creds)
        print("✅ Gmail service initialized successfully")
        return service
    except Exception as e:
        print(f"❌ Failed to initialize Gmail service: {e}")
        return None

def get_message_text(payload):
    """Extract text from email payload"""
    text = ""
    if 'parts' in payload:
        for p in payload['parts']:
            text += get_message_text(p)
    else:
        data = payload.get('body', {}).get('data')
        if data:
            try:
                decoded = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
                if 'html' in payload.get('mimeType', ''):
                    decoded = BeautifulSoup(decoded, 'html.parser').get_text()
                text += decoded
            except Exception as e:
                print(f"❌ Error decoding email: {e}")
    return text

def send_email_to_esp32(email_data):
    """Send email data to ESP32"""
    try:
        mqtt_publisher.publish(EMAIL_TOPIC, json.dumps(email_data))
        print(f"📧 Displaying: {email_data['subject']}")
        return True
    except Exception as e:
        print(f"❌ Failed to send email: {e}")
        return False

def load_and_display_emails():
    """Load emails from Gmail and display them"""
    print("📧 Starting email loading process...")
    
    service = get_gmail_service()
    if not service:
        error_msg = {
            "subject": "Gmail Setup Required",
            "from": "System",
            "summary": "Please complete Google authentication. Check the backend console.",
            "urgency": "normal",
            "timestamp": datetime.now().isoformat()
        }
        send_email_to_esp32(error_msg)
        return False
    
    try:
        print("📥 Fetching emails from Gmail...")
        result = service.users().messages().list(userId='me', maxResults=10).execute()
        messages = result.get('messages', [])
        
        if not messages:
            print("ℹ No emails found in inbox")
            no_emails_msg = {
                "subject": "No Emails Found",
                "from": "System",
                "summary": "Your inbox appears to be empty or no emails were found.",
                "urgency": "normal",
                "timestamp": datetime.now().isoformat()
            }
            send_email_to_esp32(no_emails_msg)
            return True
        
        print(f"✅ Found {len(messages)} emails in inbox")
        
        for i, msg in enumerate(messages):
            try:
                print(f"📨 Processing email {i+1}/{len(messages)}...")
                full_msg = service.users().messages().get(userId='me', id=msg['id'], format='full').execute()
                
                headers = full_msg['payload'].get('headers', [])
                subject = next((h['value'] for h in headers if h['name'] == 'Subject'), "No Subject")
                sender = next((h['value'] for h in headers if h['name'] == 'From'), "Unknown Sender")
                
                body = get_message_text(full_msg['payload'])
                #summary = body[:100] + "..." if len(body) > 100 else body

                # --- Intelligent Email Summarization ---
                if len(body.strip()) > 50:
                    try:
                        summary_result = summarizer(body, max_length=80, min_length=25, do_sample=False)
                        summary = summary_result[0]['summary_text'].strip()
                    except Exception as e:
                        print(f"❌ Summarization failed: {e}")
                        summary = body[:100] + "..." if len(body) > 100 else body
                else:
                    summary = body

                # --- Urgency Detection ---
                urgent_keywords = ['urgent', 'asap', 'immediate', 'deadline', 'today', 'important', 'now', 'attention']
                urgency = "urgent" if any(k in body.lower() for k in urgent_keywords) else "normal"


                if not summary.strip():
                    summary = "No content available"
                
                email_data = {
                    "subject": subject,
                    "from": sender,
                    "summary": summary,
                    "urgency": "normal",
                    "timestamp": datetime.now().isoformat()
                }
                
                send_email_to_esp32(email_data)
                print(f"   ✅ Displayed: {subject}")
                
                time.sleep(5)
                
            except Exception as e:
                print(f"❌ Error processing email {i+1}: {e}")
                continue
        
        return True
        
    except Exception as e:
        print(f"❌ Error accessing Gmail: {e}")
        error_msg = {
            "subject": "Gmail Access Error",
            "from": "System",
            "summary": f"Could not access emails: {str(e)}",
            "urgency": "normal",
            "timestamp": datetime.now().isoformat()
        }
        send_email_to_esp32(error_msg)
        return False

def email_display_loop():
    """Main email display loop"""
    print("🚀 Starting email display system...")
    
    sample_emails = [
        {
            "subject": "Welcome to Weather Mate! 🌤",
            "from": "Weather Mate System",
            "summary": "Your smart weather station is now active. Sensor data and emails will be displayed here.",
            "urgency": "normal"
        },
        {
            "subject": "System Status: Online ✅",
            "from": "Monitoring System",
            "summary": "All systems operational. Temperature, humidity, and gas sensors are active.",
            "urgency": "normal"
        },
        {
            "subject": "Quick Tip 💡",
            "from": "Weather Mate Tips",
            "summary": "Emails from your Gmail account will appear here once authenticated.",
            "urgency": "normal"
        }
    ]
    
    welcome_msg = {
        "subject": "Initializing System...",
        "from": "Weather Mate",
        "summary": "Setting up email connection. Please wait...",
        "urgency": "normal",
        "timestamp": datetime.now().isoformat()
    }
    send_email_to_esp32(welcome_msg)
    time.sleep(3)
    
    print("🔄 Attempting to load real emails from Gmail...")
    real_emails_loaded = load_and_display_emails()
    
    if not real_emails_loaded:
        print("📋 Falling back to sample emails...")
        for email_data in sample_emails:
            email_data["timestamp"] = datetime.now().isoformat()
            send_email_to_esp32(email_data)
            time.sleep(5)
    
    cycle_count = 0
    while True:
        cycle_count += 1
        print(f"\n🔄 Email display cycle {cycle_count}")
        
        if cycle_count % 3 == 0:
            print("🔄 Checking for new emails...")
            load_and_display_emails()
        else:
            for email_data in sample_emails:
                email_data["timestamp"] = datetime.now().isoformat()
                send_email_to_esp32(email_data)
                time.sleep(8)
        
        print("✅ Completed display cycle")

# ---------------- Flask API Routes ----------------
@app.route("/")
def home():
    return """
    <html>
        <head>
            <title>Weather Mate Backend</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; }
                .container { max-width: 800px; margin: 0 auto; }
                .status { padding: 10px; border-radius: 5px; margin: 10px 0; }
                .success { background: #d4edda; color: #155724; }
                .info { background: #d1ecf1; color: #0c5460; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🌤 Weather Mate Backend</h1>
                <div class="status info">
                    <strong>Status:</strong> System Running
                </div>
                <p>Your IoT device should now be displaying sensor data and emails.</p>
                
                <h3>Quick Actions:</h3>
                <ul>
                    <li><a href="/test_emails" target="_blank">Load Real Emails Now</a></li>
                    <li><a href="/send_test" target="_blank">Send Test Message</a></li>
                    <li><a href="/status" target="_blank">System Status</a></li>
                </ul>
                
                <h3>Gmail Setup:</h3>
                <p>If you see authentication prompts in the console, please complete the Google login process.</p>
            </div>
        </body>
    </html>
    """

@app.route("/test_emails")
def test_emails():
    """Force reload of real emails"""
    success = load_and_display_emails()
    return jsonify({
        "success": success,
        "message": "Real emails loaded" if success else "Failed to load emails"
    })

@app.route("/send_test")
def send_test():
    """Send a test email to display"""
    test_email = {
        "subject": "✅ Test Message Received!",
        "from": "Test System",
        "summary": "This confirms your Weather Mate system is working correctly. Real emails will appear once Gmail is connected.",
        "urgency": "normal",
        "timestamp": datetime.now().isoformat()
    }
    send_email_to_esp32(test_email)
    return jsonify({
        "status": "sent",
        "message": "Test message sent to ESP32 display"
    })

@app.route("/status")
def status():
    """System status page"""
    return jsonify({
        "system": "running",
        "sensor_data": latest_sensor,
        "gas_data": latest_gas_data,
        "gmail_setup": "Check console for authentication status"
    })

# ---------------- Main Start ----------------
if __name__ == "__main__":
    print("=" * 50)
    print("🚀 Starting Weather Mate Backend")
    print("=" * 50)
    
    setup_mqtt()
    start_mqtt_subscriber()
    email_thread = threading.Thread(target=email_display_loop, daemon=True)
    email_thread.start()
    
    print("\n✅ All systems starting...")
    print("📍 Web Interface: http://localhost:3001")
    print("📧 Email Display: Active")
    print("🌡 Sensor Monitoring: Active")
    print("\n💡 If prompted, complete the Google authentication in your browser")
    print("   This only needs to be done once!\n")
    
    # Test LLM with your specific input
    try:
        test_prompt = PROMPT_TEMPLATE.format(temp=29.9, humidity=68.3, gas=0)
        print(f"[TEST] Formatted Prompt: {test_prompt}")
        test_result = llm(test_prompt, max_length=100, num_return_sequences=1)
        test_quote = test_result[0]['generated_text'] if test_result and isinstance(test_result, list) and len(result) > 0 else ""
        for keyword in ["Write a short poetic quote", "100 chars max", "vivid imagery", "set a mood", "suggest an action", "room at", "humidity", "ppm gas"]:
            test_quote = test_quote.replace(keyword, "").strip()
        if not test_quote.strip() or any(keyword.lower() in test_quote.lower() for keyword in ["write", "quote", "chars", "imagery", "mood", "action", "room", "humidity", "ppm", "describe", "i don't know"]):
            print(f"[TEST] Warning: Model returned invalid output, using fallback.")
            test_quote = "Warm glow, moist air, calm breeze. Serene mood. Sip water."
        print(f"[TEST] Generated Quote: {test_quote}")
    except Exception as e:
        print(f"[TEST] Test Quote Generation Error: {str(e)}")
    
    app.run(host='0.0.0.0', port=3001, debug=False)