# 🎯 WOKWI LIVE CIRCUIT SIMULATION

## Quick Start - Copy & Paste in Wokwi

### Step 1: Go to Wokwi.com
1. Visit [wokwi.com](https://wokwi.com)
2. Click "Start New Project"
3. Select "ESP32" template

### Step 2: Replace Code
Delete the default code and paste this:

```cpp
/*
  SmartEnergyScheduler ESP32 Hardware Simulation
  Real-time appliance control with visual LED indicators
  
  Wokwi Simulation: https://wokwi.com
  Hardware: ESP32 DevKit v1
  
  Appliances (LEDs):
  - GPIO 2:  FRIDGE (Blue LED)
  - GPIO 4:  TV (Green LED) 
  - GPIO 5:  WASHING_MACHINE (Yellow LED)
  - GPIO 18: FAN (Purple LED)
  - GPIO 19: MOBILE_CHARGER (Orange LED)
  - GPIO 21: LIGHT (Red LED)
  
  Additional:
  - GPIO 22: SDA (LCD Display)
  - GPIO 23: SCL (LCD Display)
  - GPIO 25: DHT22 Sensor
*/

#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include <LiquidCrystal_I2C.h>
#include <DHT.h>

// Hardware configuration
#define DHT_PIN 25
#define DHT_TYPE DHT22

// Appliance GPIO pins
struct Appliance {
  String name;
  int pin;
  int pwm_channel;
  float max_power;
  int current_duty;
  bool is_shiftable;
};

Appliance appliances[] = {
  {"FRIDGE", 2, 0, 150.0, 0, false},
  {"TV", 4, 1, 120.0, 0, false},
  {"WASHING_MACHINE", 5, 2, 800.0, 0, true},
  {"FAN", 18, 3, 75.0, 0, true},
  {"MOBILE_CHARGER", 19, 4, 25.0, 0, true},
  {"LIGHT", 21, 5, 60.0, 0, true}
};

const int NUM_APPLIANCES = sizeof(appliances) / sizeof(appliances[0]);

// Display and sensors
LiquidCrystal_I2C lcd(0x27, 20, 4);
DHT dht(DHT_PIN, DHT_TYPE);

// Network configuration
const char* ssid = "SmartHome-ESP32";
const char* password = "smartenergy123";
WebServer server(80);

// System variables
unsigned long last_update = 0;
float total_power = 0.0;
bool system_active = false;
float temperature = 25.0;
float humidity = 50.0;

void setup() {
  Serial.begin(115200);
  delay(2000);
  
  Serial.println("🚀 SmartEnergyScheduler ESP32 Starting...");
  
  // Initialize appliance pins
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    pinMode(appliances[i].pin, OUTPUT);
    ledcSetup(appliances[i].pwm_channel, 5000, 8); // 5kHz, 8-bit resolution
    ledcAttachPin(appliances[i].pin, appliances[i].pwm_channel);
    ledcWrite(appliances[i].pwm_channel, 0); // Start OFF
    Serial.println("✓ " + appliances[i].name + " initialized on GPIO " + String(appliances[i].pin));
  }
  
  // Initialize sensors
  dht.begin();
  
  // Initialize LCD
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("SmartEnergy ESP32");
  lcd.setCursor(0, 1);
  lcd.print("Initializing...");
  
  // Setup WiFi Access Point
  WiFi.softAP(ssid, password);
  Serial.println("📡 WiFi AP Started: " + String(ssid));
  Serial.println("🌐 IP Address: " + WiFi.softAPIP().toString());
  
  // Setup web server routes
  server.on("/", handleRoot);
  server.on("/api/status", handleStatus);
  server.on("/api/control", HTTP_POST, handleControl);
  server.on("/api/reset", HTTP_POST, handleReset);
  server.begin();
  
  Serial.println("🌍 Web server started on port 80");
  Serial.println("✅ System ready!");
  
  // Show ready status on LCD
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("SmartEnergy Ready");
  lcd.setCursor(0, 1);
  lcd.print("IP: " + WiFi.softAPIP().toString());
}

void loop() {
  server.handleClient();
  
  // Update sensors every 2 seconds
  if (millis() - last_update > 2000) {
    updateSensors();
    updateDisplay();
    sendStatusSerial();
    last_update = millis();
  }
  
  // Check for serial commands
  if (Serial.available()) {
    String command = Serial.readStringUntil('\n');
    processSerialCommand(command);
  }
  
  delay(50);
}

void updateSensors() {
  // Read DHT sensor
  float new_temp = dht.readTemperature();
  float new_hum = dht.readHumidity();
  
  if (!isnan(new_temp)) temperature = new_temp;
  if (!isnan(new_hum)) humidity = new_hum;
  
  // Calculate total power consumption
  total_power = 0.0;
  system_active = false;
  
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].current_duty > 0) {
      float power = appliances[i].max_power * (appliances[i].current_duty / 255.0);
      total_power += power;
      system_active = true;
    }
  }
}

void updateDisplay() {
  lcd.clear();
  
  // Line 1: System status
  lcd.setCursor(0, 0);
  if (system_active) {
    lcd.print("ACTIVE " + String(total_power, 1) + "W");
  } else {
    lcd.print("IDLE - 0.0W");
  }
  
  // Line 2: Temperature & Humidity
  lcd.setCursor(0, 1);
  lcd.print("T:" + String(temperature, 1) + "C H:" + String(humidity, 1) + "%");
  
  // Line 3: Active appliances count
  lcd.setCursor(0, 2);
  int active_count = 0;
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].current_duty > 0) active_count++;
  }
  lcd.print("Active: " + String(active_count) + "/" + String(NUM_APPLIANCES));
  
  // Line 4: Uptime
  lcd.setCursor(0, 3);
  unsigned long uptime_sec = millis() / 1000;
  lcd.print("Up: " + String(uptime_sec) + "s");
}

void sendStatusSerial() {
  // Send JSON status via serial
  DynamicJsonDocument doc(1024);
  
  doc["uptime"] = millis() / 1000;
  doc["totalPower"] = total_power;
  doc["systemActive"] = system_active;
  
  JsonArray appliance_array = doc.createNestedArray("appliances");
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].current_duty > 0) {
      JsonObject app = appliance_array.createNestedObject();
      app["name"] = appliances[i].name;
      app["pin"] = appliances[i].pin;
      app["duty"] = appliances[i].current_duty;
      app["power"] = appliances[i].max_power * (appliances[i].current_duty / 255.0);
      app["powerPercent"] = (appliances[i].current_duty / 255.0) * 100;
      app["maxPower"] = appliances[i].max_power;
      app["isShiftable"] = appliances[i].is_shiftable;
    }
  }
  
  JsonObject sensors = doc.createNestedObject("sensors");
  sensors["temperature"] = temperature;
  sensors["humidity"] = humidity;
  sensors["voltage"] = 230.0 + random(-10, 11); // Simulated voltage variation
  sensors["current"] = total_power / 230.0;
  
  Serial.print("JSON:");
  serializeJson(doc, Serial);
  Serial.println();
}

void processSerialCommand(String command) {
  command.trim();
  
  if (command.startsWith("PWM:")) {
    // Parse PWM command: PWM:pin:duty
    int first_colon = command.indexOf(':', 4);
    int second_colon = command.indexOf(':', first_colon + 1);
    
    if (first_colon > 0 && second_colon > 0) {
      int pin = command.substring(4, first_colon).toInt();
      int duty = command.substring(second_colon + 1).toInt();
      
      setAppliancePower(pin, duty);
    }
  } else if (command == "RESET") {
    resetAllAppliances();
  } else if (command == "STATUS") {
    sendStatusSerial();
  }
}

void setAppliancePower(int pin, int duty) {
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].pin == pin) {
      appliances[i].current_duty = constrain(duty, 0, 255);
      ledcWrite(appliances[i].pwm_channel, appliances[i].current_duty);
      
      Serial.println("✓ " + appliances[i].name + " set to " + String(duty) + "/255 (" + 
                     String(appliances[i].max_power * (duty / 255.0), 1) + "W)");
      break;
    }
  }
}

void resetAllAppliances() {
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    appliances[i].current_duty = 0;
    ledcWrite(appliances[i].pwm_channel, 0);
  }
  Serial.println("🛑 All appliances reset to OFF");
}

// Web server handlers
void handleRoot() {
  String html = R"(
<!DOCTYPE html>
<html>
<head>
    <title>SmartEnergy ESP32</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial; margin: 20px; background: #f0f0f0; }
        .container { max-width: 600px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; }
        .appliance { margin: 10px 0; padding: 10px; background: #e0e0e0; border-radius: 5px; }
        .button { background: #4CAF50; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; margin: 5px; }
        .button:hover { background: #45a049; }
        .stop { background: #f44336; }
        .stop:hover { background: #da190b; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🚀 SmartEnergy ESP32 Control</h1>
        <p><strong>Total Power:</strong> <span id="power">0.0W</span></p>
        <p><strong>Temperature:</strong> <span id="temp">25.0°C</span></p>
        <p><strong>Humidity:</strong> <span id="humidity">50.0%</span></p>
        
        <h2>🏠 Appliance Controls</h2>
        <div id="appliances"></div>
        
        <h2>🎮 Quick Actions</h2>
        <button class="button" onclick="setAll(128)">50% All</button>
        <button class="button" onclick="setAll(255)">100% All</button>
        <button class="button stop" onclick="setAll(0)">🛑 STOP ALL</button>
    </div>
    
    <script>
        function setAppliance(pin, duty) {
            fetch('/api/control', {
                method: 'POST',
                headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                body: 'pin=' + pin + '&duty=' + duty
            }).then(() => updateStatus());
        }
        
        function setAll(duty) {
            [2,4,5,18,19,21].forEach(pin => setAppliance(pin, duty));
        }
        
        function updateStatus() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('power').textContent = data.totalPower.toFixed(1) + 'W';
                    document.getElementById('temp').textContent = data.sensors.temperature.toFixed(1) + '°C';
                    document.getElementById('humidity').textContent = data.sensors.humidity.toFixed(1) + '%';
                });
        }
        
        // Update every 2 seconds
        setInterval(updateStatus, 2000);
        updateStatus();
    </script>
</body>
</html>
  )";
  server.send(200, "text/html", html);
}

void handleStatus() {
  DynamicJsonDocument doc(1024);
  
  doc["uptime"] = millis() / 1000;
  doc["totalPower"] = total_power;
  doc["systemActive"] = system_active;
  
  JsonArray appliance_array = doc.createNestedArray("appliances");
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    JsonObject app = appliance_array.createNestedObject();
    app["name"] = appliances[i].name;
    app["pin"] = appliances[i].pin;
    app["duty"] = appliances[i].current_duty;
    app["power"] = appliances[i].max_power * (appliances[i].current_duty / 255.0);
    app["powerPercent"] = (appliances[i].current_duty / 255.0) * 100;
    app["maxPower"] = appliances[i].max_power;
    app["isShiftable"] = appliances[i].is_shiftable;
  }
  
  JsonObject sensors = doc.createNestedObject("sensors");
  sensors["temperature"] = temperature;
  sensors["humidity"] = humidity;
  sensors["voltage"] = 230.0;
  sensors["current"] = total_power / 230.0;
  
  String response;
  serializeJson(doc, response);
  server.send(200, "application/json", response);
}

void handleControl() {
  if (server.hasArg("pin") && server.hasArg("duty")) {
    int pin = server.arg("pin").toInt();
    int duty = server.arg("duty").toInt();
    setAppliancePower(pin, duty);
    server.send(200, "text/plain", "OK");
  } else {
    server.send(400, "text/plain", "Missing parameters");
  }
}

void handleReset() {
  resetAllAppliances();
  server.send(200, "text/plain", "All appliances reset");
}
```

### Step 3: Add Components in Wokwi

Click the "+" button and add these components:

1. **LEDs (6 total)**:
   - Red LED → GPIO 21 (LIGHT)
   - Blue LED → GPIO 2 (FRIDGE)  
   - Green LED → GPIO 4 (TV)
   - Yellow LED → GPIO 5 (WASHING_MACHINE)
   - Purple/Violet LED → GPIO 18 (FAN)
   - Orange LED → GPIO 19 (MOBILE_CHARGER)

2. **LCD Display**:
   - LCD1602 I2C → SDA: GPIO 22, SCL: GPIO 23

3. **Sensor**:
   - DHT22 → GPIO 25

4. **Resistors**:
   - 220Ω resistors for each LED

### Step 4: Wire the Circuit

Connect each LED:
```
LED Red → GPIO 21 → 220Ω → GND
LED Blue → GPIO 2 → 220Ω → GND  
LED Green → GPIO 4 → 220Ω → GND
LED Yellow → GPIO 5 → 220Ω → GND
LED Purple → GPIO 18 → 220Ω → GND
LED Orange → GPIO 19 → 220Ω → GND
```

LCD Display:
```
VCC → 3.3V
GND → GND
SDA → GPIO 22
SCL → GPIO 23
```

DHT22 Sensor:
```
VCC → 3.3V
GND → GND
DATA → GPIO 25
```

### Step 5: Run Simulation

1. Click the "▶️ Start Simulation" button
2. Watch the Serial Monitor for status messages
3. See LEDs light up when appliances are activated
4. LCD shows real-time power consumption

### Step 6: Test from Python Dashboard

1. Run the SmartEnergyScheduler dashboard
2. Go to "🔌 Hardware Circuits" tab
3. Click "Connect Hardware" 
4. Use hardware controls to see LEDs respond!

---

## 🎉 What You'll See

- **Real LEDs**: Each appliance has a colored LED that lights up
- **LCD Display**: Shows total power, temperature, active devices
- **Serial Output**: Real-time JSON data communication
- **Web Interface**: Control via ESP32 built-in web server
- **Interactive**: Click buttons in dashboard to see hardware respond!

**This is a complete visual hardware simulation that you can see working in real-time!** 🚀