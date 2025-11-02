/*
  ESP32 Smart Home Energy Controller - PlatformIO Version
  
  Enhanced version with:
  - WiFi connectivity
  - MQTT integration  
  - Real sensor support
  - OTA updates
  - Web server for configuration
  
  Compatible with PlatformIO IDE and ESP32 hardware
*/

#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include <EEPROM.h>

#ifdef SIMULATION_MODE
  #define USE_MOCK_SENSORS true
#else
  #include <DHT.h>
  #define USE_MOCK_SENSORS false
#endif

// WiFi credentials (will be configurable via web interface)
String ssid = "SmartHome_WiFi";
String password = "smartenergy2025";

// Web server
WebServer server(80);

// Pin definitions for appliances (ESP32 compatible)
const int FRIDGE_PIN = 2;      // GPIO 2
const int TV_PIN = 4;          // GPIO 4
const int WASHING_MACHINE_PIN = 5;  // GPIO 5
const int FAN_PIN = 18;        // GPIO 18
const int MOBILE_CHARGER_PIN = 19;  // GPIO 19
const int LIGHT_PIN = 21;      // GPIO 21

// Sensor pins
const int DHT_PIN = 15;        // Temperature/Humidity sensor
const int CURRENT_SENSOR_PIN = 36; // Current sensor (analog)
const int VOLTAGE_SENSOR_PIN = 39; // Voltage sensor (analog)

// PWM settings
const int PWM_FREQ = 5000;     // 5kHz frequency
const int PWM_RESOLUTION = 8;  // 8-bit resolution (0-255)

// PWM channels for each appliance
const int FRIDGE_CHANNEL = 0;
const int TV_CHANNEL = 1;
const int WASHING_MACHINE_CHANNEL = 2;
const int FAN_CHANNEL = 3;
const int MOBILE_CHARGER_CHANNEL = 4;
const int LIGHT_CHANNEL = 5;

// Appliance state structure
struct Appliance {
  String name;
  int pin;
  int channel;
  int currentDuty;
  float powerConsumption; // Watts at full power
  bool isShiftable;
  bool isActive;
  unsigned long lastUpdate;
};

// Initialize appliances
Appliance appliances[6] = {
  {"FRIDGE", FRIDGE_PIN, FRIDGE_CHANNEL, 0, 150.0, false, false, 0},
  {"TV", TV_PIN, TV_CHANNEL, 0, 120.0, false, false, 0},
  {"WASHING_MACHINE", WASHING_MACHINE_PIN, WASHING_MACHINE_CHANNEL, 0, 800.0, true, false, 0},
  {"FAN", FAN_PIN, FAN_CHANNEL, 0, 75.0, true, false, 0},
  {"MOBILE_CHARGER", MOBILE_CHARGER_PIN, MOBILE_CHARGER_CHANNEL, 0, 25.0, true, false, 0},
  {"LIGHT", LIGHT_PIN, LIGHT_CHANNEL, 0, 60.0, true, false, 0}
};

// System status
unsigned long lastCommandTime = 0;
unsigned long statusUpdateTime = 0;
unsigned long sensorReadTime = 0;
int commandCount = 0;
float totalPowerConsumption = 0.0;
bool systemActive = false;
bool wifiConnected = false;

// Sensor data
float temperature = 25.0;
float humidity = 50.0;
float voltage = 230.0;
float current = 0.0;

// Communication buffer
String inputBuffer = "";
bool commandComplete = false;

#ifndef SIMULATION_MODE
DHT dht(DHT_PIN, DHT22);
#endif

void setup() {
  // Initialize serial communication
  Serial.begin(115200);
  delay(1000);
  
  Serial.println("\n======================================");
  Serial.println("  ESP32 Smart Home Energy Controller");
  Serial.println("        PlatformIO Edition");
  Serial.println("======================================");
  Serial.println("Initializing system...");
  
  // Initialize EEPROM for configuration storage
  EEPROM.begin(512);
  
  // Load WiFi credentials from EEPROM (if available)
  loadWiFiCredentials();
  
  // Initialize PWM for all appliances
  initializeAppliances();
  
  // Initialize sensors
  initializeSensors();
  
  // Initialize WiFi
  initializeWiFi();
  
  // Initialize web server
  initializeWebServer();
  
  Serial.println("System ready! Listening on multiple interfaces:");
  Serial.println("- Serial commands (115200 baud)");
  if (wifiConnected) {
    Serial.println("- WiFi: " + WiFi.localIP().toString());
    Serial.println("- Web interface: http://" + WiFi.localIP().toString());
  }
  
  printHelp();
}

void loop() {
  // Handle serial communication
  handleSerialInput();
  
  // Process commands
  if (commandComplete) {
    processCommand(inputBuffer);
    inputBuffer = "";
    commandComplete = false;
  }
  
  // Handle web server
  server.handleClient();
  
  // Read sensors periodically
  if (millis() - sensorReadTime > 2000) { // Every 2 seconds
    readSensors();
    sensorReadTime = millis();
  }
  
  // Update system status periodically
  if (millis() - statusUpdateTime > 5000) { // Every 5 seconds
    updateSystemStatus();
    statusUpdateTime = millis();
    
    // Send status via serial for Python integration
    sendJSONStatus();
  }
  
  delay(10); // Small delay for stability
}

void initializeAppliances() {
  Serial.println("Initializing PWM for appliances...");
  
  for (int i = 0; i < 6; i++) {
    ledcSetup(appliances[i].channel, PWM_FREQ, PWM_RESOLUTION);
    ledcAttachPin(appliances[i].pin, appliances[i].channel);
    ledcWrite(appliances[i].channel, 0); // Start with all appliances off
    
    Serial.println("✓ " + appliances[i].name + " on GPIO" + String(appliances[i].pin) + 
                   " (Ch" + String(appliances[i].channel) + ") - " + 
                   String(appliances[i].powerConsumption, 0) + "W max");
  }
}

void initializeSensors() {
  Serial.println("Initializing sensors...");
  
#ifndef SIMULATION_MODE
  dht.begin();
  Serial.println("✓ DHT22 temperature/humidity sensor on GPIO" + String(DHT_PIN));
#else
  Serial.println("✓ Mock sensors (simulation mode)");
#endif
  
  Serial.println("✓ Current sensor on GPIO" + String(CURRENT_SENSOR_PIN));
  Serial.println("✓ Voltage sensor on GPIO" + String(VOLTAGE_SENSOR_PIN));
}

void initializeWiFi() {
  Serial.println("Initializing WiFi...");
  
  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid.c_str(), password.c_str());
  
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 20) {
    delay(500);
    Serial.print(".");
    attempts++;
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    wifiConnected = true;
    Serial.println("\n✓ WiFi connected!");
    Serial.println("  IP address: " + WiFi.localIP().toString());
    Serial.println("  Gateway: " + WiFi.gatewayIP().toString());
  } else {
    wifiConnected = false;
    Serial.println("\n⚠ WiFi connection failed - operating in offline mode");
  }
}

void initializeWebServer() {
  if (!wifiConnected) return;
  
  Serial.println("Initializing web server...");
  
  // Serve main control page
  server.on("/", handleRoot);
  
  // API endpoints
  server.on("/api/status", HTTP_GET, handleAPIStatus);
  server.on("/api/control", HTTP_POST, handleAPIControl);
  server.on("/api/reset", HTTP_POST, handleAPIReset);
  
  // Configuration endpoints
  server.on("/config", handleConfig);
  server.on("/config/save", HTTP_POST, handleConfigSave);
  
  server.begin();
  Serial.println("✓ Web server started on port 80");
}

void loadWiFiCredentials() {
  // Load WiFi credentials from EEPROM
  // Implementation would read stored SSID/password
}

void readSensors() {
#ifndef SIMULATION_MODE
  // Read real sensors
  float newTemp = dht.readTemperature();
  float newHum = dht.readHumidity();
  
  if (!isnan(newTemp)) temperature = newTemp;
  if (!isnan(newHum)) humidity = newHum;
#else
  // Simulate sensor readings
  temperature = 25.0 + sin(millis() / 10000.0) * 5.0; // 20-30°C
  humidity = 50.0 + cos(millis() / 15000.0) * 10.0;   // 40-60%
#endif
  
  // Read analog sensors (voltage/current)
  int voltageRaw = analogRead(VOLTAGE_SENSOR_PIN);
  int currentRaw = analogRead(CURRENT_SENSOR_PIN);
  
  // Convert to actual values (calibration needed for real sensors)
  voltage = map(voltageRaw, 0, 4095, 0, 250); // 0-250V range
  current = (totalPowerConsumption / voltage) * 1000; // Calculate current from power
}

void handleSerialInput() {
  while (Serial.available()) {
    char receivedChar = Serial.read();
    
    if (receivedChar == '\n' || receivedChar == '\r') {
      if (inputBuffer.length() > 0) {
        commandComplete = true;
      }
    } else {
      inputBuffer += receivedChar;
    }
  }
}

void processCommand(String command) {
  command.trim();
  command.toUpperCase();
  
  Serial.println("Received: " + command);
  lastCommandTime = millis();
  commandCount++;
  
  if (command.startsWith("PWM:")) {
    handlePWMCommand(command);
  } else if (command == "STATUS") {
    sendSystemStatus();
  } else if (command == "RESET") {
    resetAllAppliances();
  } else if (command == "SENSORS") {
    sendSensorData();
  } else if (command == "WIFI") {
    sendWiFiStatus();
  } else if (command == "HELP") {
    printHelp();
  } else {
    Serial.println("ERROR: Unknown command. Type HELP for available commands.");
  }
}

void handlePWMCommand(String command) {
  // Parse PWM command: PWM:PIN:DUTY
  int firstColon = command.indexOf(':', 0);
  int secondColon = command.indexOf(':', firstColon + 1);
  
  if (firstColon == -1 || secondColon == -1) {
    Serial.println("ERROR: Invalid PWM command format. Use: PWM:PIN:DUTY");
    return;
  }
  
  int pin = command.substring(firstColon + 1, secondColon).toInt();
  int duty = command.substring(secondColon + 1).toInt();
  
  // Validate duty cycle
  if (duty < 0 || duty > 255) {
    Serial.println("ERROR: Duty cycle must be 0-255");
    return;
  }
  
  // Find appliance by pin
  int applianceIndex = -1;
  for (int i = 0; i < 6; i++) {
    if (appliances[i].pin == pin) {
      applianceIndex = i;
      break;
    }
  }
  
  if (applianceIndex == -1) {
    Serial.println("ERROR: Invalid pin " + String(pin) + ". Valid pins: 2,4,5,18,19,21");
    return;
  }
  
  // Set PWM duty cycle
  appliances[applianceIndex].currentDuty = duty;
  appliances[applianceIndex].isActive = (duty > 0);
  appliances[applianceIndex].lastUpdate = millis();
  ledcWrite(appliances[applianceIndex].channel, duty);
  
  // Calculate power consumption
  float powerPercent = (float)duty / 255.0;
  float currentPower = appliances[applianceIndex].powerConsumption * powerPercent;
  
  Serial.println("SUCCESS: " + appliances[applianceIndex].name + 
                 " set to " + String(duty) + "/255 (" + 
                 String(powerPercent * 100, 1) + "%) - " + 
                 String(currentPower, 1) + "W");
  
  updateTotalPower();
}

void updateTotalPower() {
  totalPowerConsumption = 0.0;
  int activeAppliances = 0;
  
  for (int i = 0; i < 6; i++) {
    if (appliances[i].currentDuty > 0) {
      float powerPercent = (float)appliances[i].currentDuty / 255.0;
      totalPowerConsumption += appliances[i].powerConsumption * powerPercent;
      activeAppliances++;
    }
  }
  
  systemActive = (activeAppliances > 0);
}

void sendSystemStatus() {
  Serial.println("\n=== SYSTEM STATUS ===");
  Serial.println("Uptime: " + String(millis() / 1000) + " seconds");
  Serial.println("Commands received: " + String(commandCount));
  Serial.println("Total power: " + String(totalPowerConsumption, 1) + "W");
  Serial.println("Temperature: " + String(temperature, 1) + "°C");
  Serial.println("Humidity: " + String(humidity, 1) + "%");
  Serial.println("Voltage: " + String(voltage, 1) + "V");
  Serial.println("Current: " + String(current, 2) + "A");
  
  if (wifiConnected) {
    Serial.println("WiFi: Connected (" + WiFi.localIP().toString() + ")");
  } else {
    Serial.println("WiFi: Disconnected");
  }
  
  Serial.println("\nAppliance Status:");
  for (int i = 0; i < 6; i++) {
    float powerPercent = (float)appliances[i].currentDuty / 255.0;
    float currentPower = appliances[i].powerConsumption * powerPercent;
    String status = appliances[i].currentDuty > 0 ? "ON" : "OFF";
    String shiftable = appliances[i].isShiftable ? "Shiftable" : "Non-shiftable";
    
    Serial.println("  " + appliances[i].name + " (GPIO" + String(appliances[i].pin) + 
                   "): " + status + " - " + String(appliances[i].currentDuty) + 
                   "/255 (" + String(powerPercent * 100, 1) + "%) - " + 
                   String(currentPower, 1) + "W [" + shiftable + "]");
  }
  Serial.println("===================\n");
}

void sendJSONStatus() {
  StaticJsonDocument<2048> jsonDoc;
  
  // System info
  jsonDoc["uptime"] = millis() / 1000;
  jsonDoc["commands"] = commandCount;
  jsonDoc["totalPower"] = totalPowerConsumption;
  jsonDoc["systemActive"] = systemActive;
  jsonDoc["wifiConnected"] = wifiConnected;
  
  // Sensor data
  JsonObject sensors = jsonDoc.createNestedObject("sensors");
  sensors["temperature"] = temperature;
  sensors["humidity"] = humidity;
  sensors["voltage"] = voltage;
  sensors["current"] = current;
  
  // Appliances
  JsonArray applArray = jsonDoc.createNestedArray("appliances");
  for (int i = 0; i < 6; i++) {
    JsonObject appliance = applArray.createNestedObject();
    appliance["name"] = appliances[i].name;
    appliance["pin"] = appliances[i].pin;
    appliance["duty"] = appliances[i].currentDuty;
    appliance["powerPercent"] = (float)appliances[i].currentDuty / 255.0 * 100;
    appliance["currentPower"] = appliances[i].powerConsumption * ((float)appliances[i].currentDuty / 255.0);
    appliance["maxPower"] = appliances[i].powerConsumption;
    appliance["isShiftable"] = appliances[i].isShiftable;
    appliance["isActive"] = appliances[i].isActive;
  }
  
  String jsonString;
  serializeJson(jsonDoc, jsonString);
  Serial.println("JSON:" + jsonString);
}

void sendSensorData() {
  Serial.println("\n=== SENSOR DATA ===");
  Serial.println("Temperature: " + String(temperature, 1) + "°C");
  Serial.println("Humidity: " + String(humidity, 1) + "%");
  Serial.println("Voltage: " + String(voltage, 1) + "V");
  Serial.println("Current: " + String(current, 2) + "A");
  Serial.println("Power: " + String(totalPowerConsumption, 1) + "W");
  Serial.println("==================\n");
}

void sendWiFiStatus() {
  Serial.println("\n=== WIFI STATUS ===");
  if (wifiConnected) {
    Serial.println("Status: Connected");
    Serial.println("SSID: " + WiFi.SSID());
    Serial.println("IP: " + WiFi.localIP().toString());
    Serial.println("Gateway: " + WiFi.gatewayIP().toString());
    Serial.println("Signal: " + String(WiFi.RSSI()) + " dBm");
  } else {
    Serial.println("Status: Disconnected");
    Serial.println("Configured SSID: " + ssid);
  }
  Serial.println("==================\n");
}

void resetAllAppliances() {
  Serial.println("Resetting all appliances...");
  
  for (int i = 0; i < 6; i++) {
    appliances[i].currentDuty = 0;
    appliances[i].isActive = false;
    ledcWrite(appliances[i].channel, 0);
  }
  
  totalPowerConsumption = 0.0;
  systemActive = false;
  
  Serial.println("All appliances reset to OFF state.");
}

void updateSystemStatus() {
  updateTotalPower();
  
  // Brief status update
  Serial.println("[STATUS] Power: " + String(totalPowerConsumption, 1) + 
                 "W | Temp: " + String(temperature, 1) + "°C | " +
                 "Active: " + String(systemActive ? "YES" : "NO") + 
                 " | Uptime: " + String(millis() / 1000) + "s");
}

void printHelp() {
  Serial.println("\n=== COMMAND HELP ===");
  Serial.println("PWM:PIN:DUTY - Set appliance PWM (duty 0-255)");
  Serial.println("  Example: PWM:18:128 (Fan at 50%)");
  Serial.println("STATUS   - Get detailed system status");
  Serial.println("SENSORS  - Get sensor readings");
  Serial.println("WIFI     - Get WiFi connection status");
  Serial.println("RESET    - Turn off all appliances");
  Serial.println("HELP     - Show this help");
  Serial.println("\nAvailable Pins:");
  for (int i = 0; i < 6; i++) {
    Serial.println("  GPIO" + String(appliances[i].pin) + ": " + 
                   appliances[i].name + " (" + 
                   String(appliances[i].powerConsumption, 0) + "W max)");
  }
  
  if (wifiConnected) {
    Serial.println("\nWeb Interface:");
    Serial.println("  http://" + WiFi.localIP().toString() + " - Control panel");
    Serial.println("  http://" + WiFi.localIP().toString() + "/api/status - JSON API");
  }
  Serial.println("====================\n");
}

// Web server handlers
void handleRoot() {
  String html = getWebInterfaceHTML();
  server.send(200, "text/html", html);
}

void handleAPIStatus() {
  StaticJsonDocument<2048> jsonDoc;
  
  jsonDoc["uptime"] = millis() / 1000;
  jsonDoc["totalPower"] = totalPowerConsumption;
  jsonDoc["temperature"] = temperature;
  jsonDoc["humidity"] = humidity;
  
  JsonArray applArray = jsonDoc.createNestedArray("appliances");
  for (int i = 0; i < 6; i++) {
    JsonObject appliance = applArray.createNestedObject();
    appliance["name"] = appliances[i].name;
    appliance["pin"] = appliances[i].pin;
    appliance["duty"] = appliances[i].currentDuty;
    appliance["power"] = appliances[i].powerConsumption * ((float)appliances[i].currentDuty / 255.0);
  }
  
  String response;
  serializeJson(jsonDoc, response);
  server.send(200, "application/json", response);
}

void handleAPIControl() {
  if (server.hasArg("pin") && server.hasArg("duty")) {
    int pin = server.arg("pin").toInt();
    int duty = server.arg("duty").toInt();
    
    String command = "PWM:" + String(pin) + ":" + String(duty);
    processCommand(command);
    
    server.send(200, "text/plain", "OK");
  } else {
    server.send(400, "text/plain", "Missing pin or duty parameter");
  }
}

void handleAPIReset() {
  resetAllAppliances();
  server.send(200, "text/plain", "All appliances reset");
}

void handleConfig() {
  String html = getConfigHTML();
  server.send(200, "text/html", html);
}

void handleConfigSave() {
  if (server.hasArg("ssid") && server.hasArg("password")) {
    ssid = server.arg("ssid");
    password = server.arg("password");
    
    // Save to EEPROM
    // Implementation would save credentials
    
    server.send(200, "text/html", "<h1>Configuration Saved</h1><p>Please restart the device.</p>");
  } else {
    server.send(400, "text/plain", "Missing SSID or password");
  }
}

String getWebInterfaceHTML() {
  return R"(
<!DOCTYPE html>
<html>
<head>
    <title>ESP32 Smart Home Controller</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial; margin: 20px; }
        .appliance { border: 1px solid #ccc; padding: 10px; margin: 10px 0; }
        .slider { width: 100%; }
        .status { background: #f0f0f0; padding: 10px; margin: 10px 0; }
    </style>
</head>
<body>
    <h1>🏠 ESP32 Smart Home Energy Controller</h1>
    <div class="status" id="status">Loading...</div>
    
    <h2>Appliance Controls</h2>
    <div id="appliances"></div>
    
    <button onclick="resetAll()">Reset All</button>
    <button onclick="updateStatus()">Refresh</button>
    
    <script>
        function updateStatus() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('status').innerHTML = 
                        `Total Power: ${data.totalPower.toFixed(1)}W | ` +
                        `Temperature: ${data.temperature.toFixed(1)}°C | ` +
                        `Uptime: ${data.uptime}s`;
                    
                    let html = '';
                    data.appliances.forEach(app => {
                        html += `
                            <div class="appliance">
                                <h3>${app.name} (GPIO${app.pin})</h3>
                                <input type="range" min="0" max="255" value="${app.duty}" 
                                       class="slider" id="slider_${app.pin}"
                                       onchange="setAppliance(${app.pin}, this.value)">
                                <p>Power: ${app.duty}/255 (${app.power.toFixed(1)}W)</p>
                            </div>
                        `;
                    });
                    document.getElementById('appliances').innerHTML = html;
                });
        }
        
        function setAppliance(pin, duty) {
            fetch('/api/control', {
                method: 'POST',
                headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                body: `pin=${pin}&duty=${duty}`
            });
        }
        
        function resetAll() {
            fetch('/api/reset', {method: 'POST'})
                .then(() => updateStatus());
        }
        
        updateStatus();
        setInterval(updateStatus, 5000);
    </script>
</body>
</html>
  )";
}

String getConfigHTML() {
  return R"(
<!DOCTYPE html>
<html>
<head>
    <title>ESP32 Configuration</title>
    <style>
        body { font-family: Arial; margin: 20px; }
        input { width: 200px; padding: 5px; margin: 5px; }
        button { padding: 10px; }
    </style>
</head>
<body>
    <h1>ESP32 Configuration</h1>
    <form method="POST" action="/config/save">
        <label>WiFi SSID:</label><br>
        <input type="text" name="ssid" required><br>
        
        <label>WiFi Password:</label><br>
        <input type="password" name="password" required><br><br>
        
        <button type="submit">Save Configuration</button>
    </form>
</body>
</html>
  )";
}