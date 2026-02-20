# #include <WiFi.h>
# #include <PubSubClient.h>
# #include <Wire.h>
# #include <Adafruit_GFX.h>
# #include <Adafruit_SH110X.h>
# #include <Adafruit_ST7789.h>
# #include <DHT.h>
# #include <ArduinoJson.h>

# // ---------------- WiFi & MQTT ----------------
# const char* ssid = "Dialog 4G";
# const char* password = "0R9MGJ621H8";
# const char* mqtt_server = "broker.hivemq.com";

# WiFiClient espClient;
# PubSubClient client(espClient);

# // ---------------- DHT11 ----------------
# #define DHTPIN 4
# #define DHTTYPE DHT11
# DHT dht(DHTPIN, DHTTYPE);

# // ---------------- MQ-2 Gas Sensor ----------------
# #define MQ2_PIN 2          // Analog pin for MQ-2 sensor
# #define MQ2_DIGITAL_PIN 3  // Digital pin for MQ-2 sensor
# int gasValue = 0;          // Analog gas value
# bool gasAlert = false;     // Gas alert status

# // ---------------- OLED ----------------
# #define SCREEN_WIDTH 128
# #define SCREEN_HEIGHT 64
# #define SCREEN_ADDRESS 0x3C
# Adafruit_SH1106G display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire);

# // ---------------- TFT ----------------
# #define TFT_CS   10
# #define TFT_DC   8
# #define TFT_RST  9
# Adafruit_ST7789 tft = Adafruit_ST7789(TFT_CS, TFT_DC, TFT_RST);

# // ---------------- Face LEDs ----------------
# #define LED_NORMAL 14
# #define LED_HOT 7
# #define LED_COLD 6
# #define LED_HUMID 5

# // ---------------- MQTT Topics ----------------
# const char* SENSOR_TOPIC = "iot/sensor/data";     
# const char* DISPLAY_TOPIC = "iot/quotes/display"; 
# const char* EMAIL_TOPIC = "auralink/backend/emails";
# const char* GAS_TOPIC = "iot/gas/data";

# enum FaceType { NORMAL, HOT, COLD, HUMID, GAS_ALERT };
# FaceType currentFace = NORMAL;

# // Variables to store latest data
# String currentQuote = "Waiting for sensor data...";
# String currentFaceStr = "NORMAL";
# float currentTemp = 0.0;
# float currentHum = 0.0;

# // Email variables
# String emailSubject = "Connecting to backend...";
# String emailFrom = "System";
# String emailSummary = "Establishing connection with Python backend";
# String emailUrgency = "normal";
# unsigned long lastEmailTime = 0;
# int emailCount = 0;
# bool hasReceivedEmail = false;

# // Sensor reading variables
# unsigned long lastSensorRead = 0;
# const unsigned long SENSOR_READ_INTERVAL = 2000;
# unsigned long lastGasRead = 0;
# const unsigned long GAS_READ_INTERVAL = 1000;
# float liveTemp = 0.0;
# float liveHum = 0.0;

# // Connection status
# unsigned long lastMQTTMessage = 0;
# bool mqttConnected = false;

# // Gas sensor calibration
# int cleanAirValue = 100;
# int gasThreshold = 300;

# // TFT Display dimensions
# #define TFT_WIDTH 240
# #define TFT_HEIGHT 320

# // ---------------- Display Rotation ----------------
# enum DisplayMode { 
#   SENSOR_DISPLAY, 
#   QUOTE_DISPLAY, 
#   EMAIL_DISPLAY, 
#   SUMMARY_DISPLAY 
# };
# DisplayMode currentDisplayMode = SENSOR_DISPLAY;
# unsigned long lastDisplayChange = 0;
# const unsigned long DISPLAY_CHANGE_INTERVAL = 8000; // Increased to 8 seconds for better readability
# unsigned long lastDisplayUpdate = 0;
# const unsigned long DISPLAY_UPDATE_INTERVAL = 1000; // Update current screen every 1 second
# bool forceDisplayUpdate = true;
# bool displayInitialized = false;

# // ---------------- WiFi Setup ----------------
# void setup_wifi() {
#   Serial.print("Connecting to WiFi...");
#   WiFi.begin(ssid, password);
#   while (WiFi.status() != WL_CONNECTED) { 
#     delay(500); 
#     Serial.print("."); 
#   }
#   Serial.println(" ✅ Connected!");
#   Serial.print("IP Address: ");
#   Serial.println(WiFi.localIP());
# }

# // ---------------- MQTT Callback ----------------
# void callback(char* topic, byte* payload, unsigned int length) {
#   lastMQTTMessage = millis();
  
#   Serial.print("📨 Message arrived on topic: ");
#   Serial.println(topic);
  
#   if (strcmp(topic, DISPLAY_TOPIC) == 0) {
#     handleQuoteMessage(payload, length);
#   } else if (strcmp(topic, EMAIL_TOPIC) == 0) {
#     handleEmailMessage(payload, length);
#   }
  
#   forceDisplayUpdate = true; // Force display update when new data arrives
# }

# // ---------------- Handle Quote Messages ----------------
# void handleQuoteMessage(byte* payload, unsigned int length) {
#   String payloadStr;
#   for (int i = 0; i < length; i++) {
#     payloadStr += (char)payload[i];
#   }

#   Serial.println("=== QUOTE DATA ===");
  
#   StaticJsonDocument<512> doc;
#   DeserializationError error = deserializeJson(doc, payloadStr);
  
#   if (error) {
#     Serial.print("❌ Quote JSON deserialize failed: ");
#     Serial.println(error.c_str());
#     return;
#   }
  
#   currentTemp = doc["temperature"] | 0.0;
#   currentHum = doc["humidity"] | 0.0;
#   currentFaceStr = doc["face"] | "NORMAL";
#   currentQuote = doc["quote"] | "No quote generated";

#   Serial.println("✅✅✅ QUOTE DATA PARSED:");
#   Serial.print("   Temperature: "); Serial.println(currentTemp);
#   Serial.print("   Humidity: "); Serial.println(currentHum);
#   Serial.print("   Face: "); Serial.println(currentFaceStr);
#   Serial.print("   Quote: "); Serial.println(currentQuote);

#   updateLEDs();
#   updateOLEDFace();
# }

# // ---------------- Handle Email Messages ----------------
# void handleEmailMessage(byte* payload, unsigned int length) {
#   String payloadStr;
#   for (int i = 0; i < length; i++) {
#     payloadStr += (char)payload[i];
#   }

#   Serial.println("=== EMAIL DATA ===");
  
#   StaticJsonDocument<512> doc;
#   DeserializationError error = deserializeJson(doc, payloadStr);
  
#   if (error) {
#     Serial.print("❌ Email JSON deserialize failed: ");
#     Serial.println(error.c_str());
#     return;
#   }
  
#   if (doc.containsKey("subject")) {
#     emailSubject = doc["subject"].as<String>();
#   } else {
#     emailSubject = "No Subject";
#   }
  
#   if (doc.containsKey("from")) {
#     emailFrom = doc["from"].as<String>();
#   } else {
#     emailFrom = "Unknown Sender";
#   }
  
#   if (doc.containsKey("summary")) {
#     emailSummary = doc["summary"].as<String>();
#   } else {
#     emailSummary = "No summary available";
#   }
  
#   if (doc.containsKey("urgency")) {
#     emailUrgency = doc["urgency"].as<String>();
#   } else {
#     emailUrgency = "normal";
#   }

#   lastEmailTime = millis();
#   emailCount++;
#   hasReceivedEmail = true;

#   Serial.println("✅✅✅ EMAIL DATA PARSED:");
#   Serial.print("   Subject: "); Serial.println(emailSubject);
#   Serial.print("   From: "); Serial.println(emailFrom);
#   Serial.print("   Summary: "); Serial.println(emailSummary);
#   Serial.print("   Urgency: "); Serial.println(emailUrgency);
#   Serial.print("   Total emails: "); Serial.println(emailCount);
# }

# // ---------------- Read Gas Sensor ----------------
# void readGasSensor() {
#   unsigned long currentTime = millis();
  
#   if (currentTime - lastGasRead >= GAS_READ_INTERVAL) {
#     gasValue = analogRead(MQ2_PIN);
#     bool digitalAlert = digitalRead(MQ2_DIGITAL_PIN);
    
#     bool previousGasAlert = gasAlert;
#     gasAlert = (gasValue > gasThreshold) || digitalAlert;
    
#     if (gasAlert != previousGasAlert) {
#       if (gasAlert) {
#         currentFaceStr = "GAS ALERT";
#         Serial.println("🚨🚨🚨 GAS ALERT TRIGGERED! 🚨🚨🚨");
#       } else {
#         currentFaceStr = "NORMAL";
#         Serial.println("✅ Gas level returned to normal");
#       }
#       updateLEDs();
#       updateOLEDFace();
#       forceDisplayUpdate = true;
#     }
    
#     lastGasRead = currentTime;
#     publishGasData();
#   }
# }

# // ---------------- Publish Gas Data ----------------
# void publishGasData() {
#   StaticJsonDocument<200> gasDoc;
#   gasDoc["gas_value"] = gasValue;
#   gasDoc["gas_alert"] = gasAlert;
#   gasDoc["gas_level"] = map(gasValue, cleanAirValue, 1023, 0, 100);
  
#   char gasPayload[200];
#   serializeJson(gasDoc, gasPayload);
  
#   if (client.publish(GAS_TOPIC, gasPayload)) {
#     Serial.print("📤 Published gas data - Value: ");
#     Serial.print(gasValue);
#     Serial.print(" | Alert: ");
#     Serial.println(gasAlert ? "YES" : "NO");
#   } else {
#     Serial.println("❌ Failed to publish gas data!");
#   }
# }
# #display
# // ---------------- Update TFT Display Based on Mode ----------------
# void updateTFTDisplay() {
#   unsigned long currentTime = millis();
  
#   // Only update display if enough time has passed or forced update
#   if (!forceDisplayUpdate && (currentTime - lastDisplayUpdate < DISPLAY_UPDATE_INTERVAL)) {
#     return;
#   }
  
#   switch(currentDisplayMode) {
#     case SENSOR_DISPLAY:
#       displaySensorScreen();
#       break;
#     case QUOTE_DISPLAY:
#       displayQuoteScreen();
#       break;
#     case EMAIL_DISPLAY:
#       displayEmailScreen();
#       break;
#     case SUMMARY_DISPLAY:
#       displaySummaryScreen();
#       break;
#   }
  
#   forceDisplayUpdate = false;
#   lastDisplayUpdate = currentTime;
# }

# // ---------------- Sensor Data Screen ----------------
# void displaySensorScreen() {
#   tft.fillScreen(ST77XX_BLACK);
  
#   // Header
#   tft.setTextColor(ST77XX_CYAN);
#   tft.setTextSize(2);
#   tft.setCursor(70, 10);
#   tft.println("SENSORS");
  
#   // Draw separator line
#   tft.drawFastHLine(0, 35, TFT_WIDTH, ST77XX_WHITE);
  
#   // Temperature
#   tft.setTextColor(ST77XX_RED);
#   tft.setTextSize(3);
#   tft.setCursor(40, 50);
#   tft.print(liveTemp, 1);
#   tft.println(" C");
  
#   // Humidity
#   tft.setTextColor(ST77XX_BLUE);
#   tft.setCursor(40, 90);
#   tft.print(liveHum, 1);
#   tft.println(" %");
  
#   // Gas Level
#   tft.setTextColor(ST77XX_ORANGE);
#   tft.setCursor(40, 130);
#   tft.print(gasValue);
#   tft.println(" PPM");
  
#   // Condition Indicator
#   tft.setTextSize(2);
#   tft.setCursor(40, 180);
#   if (currentFaceStr == "HOT") {
#     tft.setTextColor(ST77XX_RED);
#     tft.println("HOT WEATHER");
#   } else if (currentFaceStr == "COLD") {
#     tft.setTextColor(ST77XX_BLUE);
#     tft.println("COLD WEATHER");
#   } else if (currentFaceStr == "HUMID") {
#     tft.setTextColor(ST77XX_GREEN);
#     tft.println("HUMID AIR");
#   } else if (currentFaceStr == "GAS ALERT") {
#     tft.setTextColor(ST77XX_ORANGE);
#     tft.println("GAS ALERT!");
#   } else {
#     tft.setTextColor(ST77XX_WHITE);
#     tft.println("NORMAL");
#   }
  
#   // Footer
#   displayScreenFooter("Sensor Data");
# }

# // ---------------- Quote Screen ----------------
# void displayQuoteScreen() {
#   tft.fillScreen(ST77XX_BLACK);
  
#   // Header
#   tft.setTextColor(ST77XX_YELLOW);
#   tft.setTextSize(2);
#   tft.setCursor(80, 10);
#   tft.println("QUOTE");
  
#   // Draw separator line
#   tft.drawFastHLine(0, 35, TFT_WIDTH, ST77XX_WHITE);
  
#   // Quote Text
#   tft.setTextColor(ST77XX_WHITE);
#   tft.setTextSize(2);
#   displayWrappedText(currentQuote, 10, 50, TFT_WIDTH - 20, 25, 2);
  
#   // Current Weather
#   tft.setTextSize(1);
#   tft.setCursor(10, 200);
#   tft.print("Based on: ");
#   tft.print(currentTemp, 1);
#   tft.print("C ");
#   tft.print(currentHum, 1);
#   tft.print("%");
  
#   // Mood
#   tft.setCursor(10, 220);
#   tft.print("Mood: ");
#   tft.print(currentFaceStr);
  
#   // Footer
#   displayScreenFooter("Daily Quote");
# }

# // ---------------- Email Screen ----------------
# void displayEmailScreen() {
#   tft.fillScreen(ST77XX_BLACK);
  
#   // Header
#   tft.setTextColor(ST77XX_GREEN);
#   tft.setTextSize(2);
#   tft.setCursor(80, 10);
#   tft.println("EMAIL");
  
#   // Draw separator line
#   tft.drawFastHLine(0, 35, TFT_WIDTH, ST77XX_WHITE);
  
#   // Email Count
#   tft.setTextColor(ST77XX_CYAN);
#   tft.setTextSize(2);
#   tft.setCursor(80, 50);
#   tft.print("Total: ");
#   tft.print(emailCount);
  
#   // Latest Email Subject
#   tft.setTextColor(ST77XX_WHITE);
#   tft.setTextSize(1);
#   tft.setCursor(10, 90);
#   tft.println("Latest Subject:");
  
#   tft.setTextSize(2);
#   displayWrappedText(emailSubject, 10, 110, TFT_WIDTH - 20, 25, 2);
  
#   // Sender
#   tft.setTextSize(1);
#   tft.setCursor(10, 180);
#   tft.print("From: ");
#   tft.print(emailFrom);
  
#   // Urgency
#   tft.setCursor(10, 200);
#   tft.print("Urgency: ");
#   tft.print(emailUrgency);
  
#   // Last Update
#   tft.setCursor(10, 220);
#   tft.print("Updated: ");
#   if (hasReceivedEmail) {
#     tft.print((millis() - lastEmailTime) / 1000);
#     tft.print("s ago");
#   } else {
#     tft.print("Never");
#   }
  
#   // Footer
#   displayScreenFooter("Email Summary");
# }

# // ---------------- Summary Screen ----------------
# void displaySummaryScreen() {
#   tft.fillScreen(ST77XX_BLACK);
  
#   // Header
#   tft.setTextColor(ST77XX_MAGENTA);
#   tft.setTextSize(2);
#   tft.setCursor(70, 10);
#   tft.println("SUMMARY");
  
#   // Draw separator line
#   tft.drawFastHLine(0, 35, TFT_WIDTH, ST77XX_WHITE);
  
#   // Current Readings
#   tft.setTextColor(ST77XX_WHITE);
#   tft.setTextSize(1);
#   tft.setCursor(10, 50);
#   tft.println("CURRENT READINGS:");
  
#   tft.setTextSize(2);
#   tft.setCursor(20, 70);
#   tft.print("Temp: ");
#   tft.print(liveTemp, 1);
#   tft.println("C");
  
#   tft.setCursor(20, 100);
#   tft.print("Hum:  ");
#   tft.print(liveHum, 1);
#   tft.println("%");
  
#   tft.setCursor(20, 130);
#   tft.print("Gas:  ");
#   tft.print(gasValue);
#   tft.println(" PPM");
  
#   // Status
#   tft.setTextSize(1);
#   tft.setCursor(10, 170);
#   tft.println("SYSTEM STATUS:");
  
#   tft.setCursor(20, 190);
#   tft.print("Emails: ");
#   tft.print(emailCount);
  
#   tft.setCursor(20, 205);
#   tft.print("Condition: ");
#   tft.print(currentFaceStr);
  
#   tft.setCursor(20, 220);
#   tft.print("MQTT: ");
#   tft.print(mqttConnected ? "Connected" : "Disconnected");
  
#   tft.setCursor(20, 235);
#   tft.print("WiFi: ");
#   tft.print(WiFi.SSID());
  
#   // Footer
#   displayScreenFooter("System Summary");
# }

# // ---------------- Display Screen Footer ----------------
# void displayScreenFooter(const char* screenName) {
#   tft.setTextSize(1);
#   tft.setTextColor(ST77XX_WHITE);
#   tft.setCursor(10, 280);
#   tft.print(screenName);
  
#   // Display mode indicator
#   tft.setCursor(180, 280);
#   tft.print("Page ");
#   tft.print(currentDisplayMode + 1);
#   tft.print("/4");
  
#   // Next change timer
#   unsigned long timeLeft = (DISPLAY_CHANGE_INTERVAL - (millis() - lastDisplayChange)) / 1000;
#   tft.setCursor(100, 300);
#   tft.print("Next in: ");
#   tft.print(timeLeft);
#   tft.print("s");
# }

# // ---------------- Display Wrapped Text on TFT ----------------
# void displayWrappedText(String text, int x, int y, int maxWidth, int lineHeight, int textSize) {
#   tft.setTextSize(textSize);
#   String currentLine = "";
  
#   for (int i = 0; i < text.length(); i++) {
#     char c = text[i];
#     currentLine += c;
    
#     int16_t x1, y1;
#     uint16_t w, h;
#     tft.getTextBounds(currentLine, 0, 0, &x1, &y1, &w, &h);
    
#     if (w > maxWidth || c == '\n') {
#       if (c != '\n') {
#         currentLine.remove(currentLine.length() - 1);
#         i--;
#       } else {
#         currentLine.remove(currentLine.length() - 1);
#       }
      
#       tft.setCursor(x, y);
#       tft.println(currentLine);
#       y += lineHeight;
#       currentLine = "";
      
#       // Stop if we run out of space
#       if (y > 250) {
#         tft.setCursor(x, y);
#         tft.println("...");
#         break;
#       }
#     }
#   }
  
#   if (currentLine.length() > 0 && y <= 250) {
#     tft.setCursor(x, y);
#     tft.println(currentLine);
#   }
# }
# #on the led lights
# // ---------------- Update LEDs ----------------
# void updateLEDs() {
#   digitalWrite(LED_HOT, LOW);
#   digitalWrite(LED_COLD, LOW);
#   digitalWrite(LED_HUMID, LOW);
#   digitalWrite(LED_NORMAL, LOW);
  
#   if (currentFaceStr == "HOT") {
#     digitalWrite(LED_HOT, HIGH);
#   } else if (currentFaceStr == "COLD") {
#     digitalWrite(LED_COLD, HIGH);
#   } else if (currentFaceStr == "HUMID") {
#     digitalWrite(LED_HUMID, HIGH);
#   } else {
#     digitalWrite(LED_NORMAL, HIGH);
#   }
# }

# // ---------------- Update OLED Face ----------------
# void updateOLEDFace() {
#   if (currentFaceStr == "HOT") {
#     currentFace = HOT;
#   } else if (currentFaceStr == "COLD") {
#     currentFace = COLD;
#   } else if (currentFaceStr == "HUMID") {
#     currentFace = HUMID;
#   } else if (currentFaceStr == "GAS ALERT") {
#     currentFace = GAS_ALERT;
#   } else {
#     currentFace = NORMAL;
#   }
# }

# // ---------------- Rotate Display Mode ----------------
# void rotateDisplayMode() {
#   unsigned long currentTime = millis();
  
#   if (currentTime - lastDisplayChange >= DISPLAY_CHANGE_INTERVAL) {
#     currentDisplayMode = (DisplayMode)((currentDisplayMode + 1) % 4);
#     lastDisplayChange = currentTime;
#     forceDisplayUpdate = true;
    
#     Serial.print("🔄 Display mode changed to: ");
#     switch(currentDisplayMode) {
#       case SENSOR_DISPLAY: Serial.println("Sensor Data"); break;
#       case QUOTE_DISPLAY: Serial.println("Quote Display"); break;
#       case EMAIL_DISPLAY: Serial.println("Email Summary"); break;
#       case SUMMARY_DISPLAY: Serial.println("System Summary"); break;
#     }
#   }
# }

# // ---------------- Read Sensor Data ----------------
# void readSensorData() {
#   unsigned long currentTime = millis();
  
#   if (currentTime - lastSensorRead >= SENSOR_READ_INTERVAL) {
#     float temp = dht.readTemperature();
#     float hum = dht.readHumidity();
    
#     if (!isnan(temp) && !isnan(hum)) {
#       liveTemp = temp;
#       liveHum = hum;
#       lastSensorRead = currentTime;
      
#       // Only force update if we're showing relevant screens
#       if (currentDisplayMode == SENSOR_DISPLAY || currentDisplayMode == SUMMARY_DISPLAY) {
#         forceDisplayUpdate = true;
#       }
      
#       publishSensorData();
#     } else {
#       Serial.println("❌ Failed to read from DHT sensor!");
#     }
#   }
# }

# // ---------------- Publish Sensor Data ----------------
# void publishSensorData() {
#   StaticJsonDocument<200> sensorDoc;
#   sensorDoc["temperature"] = liveTemp;
#   sensorDoc["humidity"] = liveHum;
  
#   char sensorPayload[200];
#   serializeJson(sensorDoc, sensorPayload);
  
#   if (client.publish(SENSOR_TOPIC, sensorPayload)) {
#     Serial.print("📤 Published sensor data - Temp: ");
#     Serial.print(liveTemp);
#     Serial.print("°C, Hum: ");
#     Serial.print(liveHum);
#     Serial.println("%");
#   } else {
#     Serial.println("❌ Failed to publish sensor data!");
#   }
# }

# // ---------------- MQTT Reconnect ----------------
# void reconnect() {
#   while (!client.connected()) {
#     Serial.print("🔗 Connecting to MQTT...");
    
#     String clientId = "ESP32Client-";
#     clientId += String(random(0xffff), HEX);
    
#     if (client.connect(clientId.c_str())) {
#       Serial.println(" ✅ Connected!");
      
#       client.subscribe(DISPLAY_TOPIC);
#       client.subscribe(EMAIL_TOPIC);
      
#       mqttConnected = true;
#       lastMQTTMessage = millis();
#       forceDisplayUpdate = true;
      
#     } else {
#       Serial.print(" ❌ failed, rc=");
#       Serial.print(client.state());
#       Serial.println(" retrying in 5 seconds...");
#       mqttConnected = false;
#       delay(5000);
#     }
#   }
# }

# // ---------------- OLED Face Animation ----------------
# void drawFace(FaceType type, float openness) {
#   display.clearDisplay();
#   int eyeY = 20, eyeWidth = 25, eyeMaxHeight = 25, cornerRadius = 3;
#   int currentHeight = eyeMaxHeight * openness;

#   display.fillRoundRect(30, eyeY - currentHeight / 2, eyeWidth, max(currentHeight, 2), cornerRadius, SH110X_WHITE);
#   display.fillRoundRect(78, eyeY - currentHeight / 2, eyeWidth, max(currentHeight, 2), cornerRadius, SH110X_WHITE);

#   switch(type) {
#     case NORMAL:
#       display.drawLine(50, 50, 78, 50, SH110X_WHITE); 
#       break;
#     case HOT:
#       display.drawLine(50, 55, 64, 45, SH110X_WHITE);
#       display.drawLine(64, 45, 78, 55, SH110X_WHITE);
#       break;
#     case COLD:
#       display.drawLine(50, 45, 64, 55, SH110X_WHITE);
#       display.drawLine(64, 55, 78, 45, SH110X_WHITE); 
#       break;
#     case HUMID:
#       display.drawCircle(64, 52, 8, SH110X_WHITE); 
#       break;
#     case GAS_ALERT:
#       display.fillRoundRect(60, 20, 8, 25, 2, SH110X_WHITE);
#       display.fillRoundRect(60, 50, 8, 8, 4, SH110X_WHITE);
#       break;
#   }
#   display.display();
# }

# // ---------------- Check MQTT Connection Status ----------------
# void checkMQTTStatus() {
#   unsigned long currentTime = millis();
  
#   if (mqttConnected && (currentTime - lastMQTTMessage > 30000)) {
#     Serial.println("⚠️  No MQTT messages received for 30 seconds. Checking connection...");
#     forceDisplayUpdate = true;
#   }
# }

# // ---------------- Setup ----------------
# void setup() {
#   Serial.begin(115200);
#   Serial.println("\n🚀 Starting Air Quality Monitor Device...");
  
#   // Initialize MQ-2 sensor pins
#   pinMode(MQ2_PIN, INPUT);
#   pinMode(MQ2_DIGITAL_PIN, INPUT);
  
#   Wire.begin(20, 21);
#   if (!display.begin(SCREEN_ADDRESS, true)) {
#     Serial.println("❌ OLED not found!");
#     while(1);
#   }
#   Serial.println("✅ OLED initialized");
  
#   // Initialize TFT
#   tft.init(TFT_WIDTH, TFT_HEIGHT);
#   tft.setRotation(3);
#   tft.fillScreen(ST77XX_BLACK);
#   Serial.println("✅ TFT initialized");
  
#   dht.begin();
#   Serial.println("✅ DHT11 initialized");
  
#   Serial.println("✅ MQ-2 Gas Sensor initialized");
  
#   setup_wifi();
  
#   client.setServer(mqtt_server, 1883);
#   client.setCallback(callback);
#   client.setBufferSize(1024);
  
#   pinMode(LED_NORMAL, OUTPUT);
#   pinMode(LED_HOT, OUTPUT);
#   pinMode(LED_COLD, OUTPUT);
#   pinMode(LED_HUMID, OUTPUT);
  
#   updateLEDs();
  
#   // Initial sensor readings
#   readSensorData();
#   readGasSensor();
  
#   // Show initial display
#   updateTFTDisplay();
  
#   Serial.println("✅ Setup complete!");
#   Serial.println("📊 TFT Display: Active with optimized rotation");
#   Serial.println("🔄 Display will rotate every 8 seconds");
# }

# // ---------------- Loop ----------------
# void loop() {
#   if (!client.connected()) {
#     mqttConnected = false;
#     reconnect();
#   }
#   client.loop();

#   readSensorData();
#   readGasSensor();
#   checkMQTTStatus();
#   rotateDisplayMode();

#   // Update display if needed (with timing control)
#   updateTFTDisplay();

#   // Simple OLED animation - less frequent
#   static unsigned long lastAnimation = 0;
#   if (millis() - lastAnimation > 3000) { // Reduced frequency
#     for(float o = 1.0; o >= 0; o -= 0.5) { 
#       drawFace(currentFace, o); 
#       delay(50); 
#     }
#     for(float o = 0; o <= 1.0; o += 0.5) { 
#       drawFace(currentFace, o); 
#       delay(50); 
#     }
#     lastAnimation = millis();
#   }
  
#   // Small delay to prevent overwhelming the processor
#   delay(50);
# }