
/*
🚀 ENHANCED SMART GRID ESP32 CONTROLLER 🚀
Complete appliance management with power monitoring and ML integration
*/

#include <WiFi.h>
#include <ArduinoJson.h>
#include <WebSocketsServer.h>
#include <ESPAsyncWebServer.h>

// WiFi credentials (for simulation)
const char* ssid = "SmartGrid_Network";
const char* password = "SmartGrid2024";

// Appliance pins configuration
struct Appliance {
  int ledPin;
  int relayPin;
  float power;
  bool status;
  String name;
};

Appliance appliances[] = {
  {2, 22, 2.5, false, "washer"},
  {4, 23, 3.0, false, "dryer"},
  {5, 21, 1.8, false, "dishwasher"},
  {18, 19, 4.0, false, "ac"},
  {16, 17, 2.8, false, "water_heater"},
  {25, 26, 7.2, false, "ev_charger"}
};

const int NUM_APPLIANCES = 6;

// Power monitoring pins
const int POWER_SENSOR_PIN = 34;
const int VOLTAGE_SENSOR_PIN = 35;

// Communication
WebSocketsServer webSocket = WebSocketsServer(81);
AsyncWebServer server(80);

// Global variables
float totalPower = 0.0;
float gridVoltage = 240.0;
unsigned long lastUpdateTime = 0;
bool mlControlEnabled = true;

void setup() {
  Serial.begin(115200);
  Serial.println("🚀 Smart Grid ESP32 Controller Starting...");
  
  // Initialize appliance pins
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    pinMode(appliances[i].ledPin, OUTPUT);
    pinMode(appliances[i].relayPin, OUTPUT);
    digitalWrite(appliances[i].ledPin, LOW);
    digitalWrite(appliances[i].relayPin, LOW);
    Serial.println("Initialized " + appliances[i].name + " - LED:" + 
                   String(appliances[i].ledPin) + " Relay:" + String(appliances[i].relayPin));
  }
  
  // Initialize sensors
  pinMode(POWER_SENSOR_PIN, INPUT);
  pinMode(VOLTAGE_SENSOR_PIN, INPUT);
  
  // WiFi setup (simulation mode)
  WiFi.mode(WIFI_AP);
  WiFi.softAP(ssid, password);
  Serial.println("WiFi AP Started: " + String(ssid));
  Serial.println("IP Address: " + WiFi.softAPIP().toString());
  
  // WebSocket setup
  webSocket.begin();
  webSocket.onEvent(webSocketEvent);
  
  // Web server routes
  setupWebServer();
  
  Serial.println("✅ ESP32 Smart Grid Controller Ready!");
  Serial.println("📡 Waiting for ML commands...");
  
  // Demo startup sequence
  startupDemo();
}

void loop() {
  webSocket.loop();
  
  // Update power readings
  updatePowerMonitoring();
  
  // Process serial commands
  processSerialCommands();
  
  // Send status updates
  if (millis() - lastUpdateTime > 1000) {
    sendStatusUpdate();
    lastUpdateTime = millis();
  }
  
  // Visual heartbeat
  static unsigned long heartbeat = 0;
  if (millis() - heartbeat > 2000) {
    Serial.println("💓 Heartbeat - Total Power: " + String(totalPower) + "kW");
    heartbeat = millis();
  }
  
  delay(50);
}

void startupDemo() {
  Serial.println("🎬 Running startup demo...");
  
  // Sequential LED test
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    digitalWrite(appliances[i].ledPin, HIGH);
    Serial.println("✨ Testing " + appliances[i].name);
    delay(300);
    digitalWrite(appliances[i].ledPin, LOW);
    delay(100);
  }
  
  // All on briefly
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    digitalWrite(appliances[i].ledPin, HIGH);
    digitalWrite(appliances[i].relayPin, HIGH);
  }
  delay(1000);
  
  // All off
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    digitalWrite(appliances[i].ledPin, LOW);
    digitalWrite(appliances[i].relayPin, LOW);
  }
  
  Serial.println("✅ Demo complete - System ready for ML control");
}

void updatePowerMonitoring() {
  // Simulate power readings
  float voltage = 240.0 + random(-5, 6); // 235-245V
  float current = 0.0;
  
  // Calculate total current from active appliances
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].status) {
      current += appliances[i].power * 1000 / voltage; // Convert kW to A
    }
  }
  
  totalPower = voltage * current / 1000; // Convert back to kW
  gridVoltage = voltage;
}

void processSerialCommands() {
  if (Serial.available()) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    
    Serial.println("📨 Received: " + command);
    
    // Parse JSON commands
    if (command.startsWith("{")) {
      parseJsonCommand(command);
    } else {
      // Simple text commands
      processTextCommand(command);
    }
  }
}

void parseJsonCommand(String jsonStr) {
  StaticJsonDocument<512> doc;
  DeserializationError error = deserializeJson(doc, jsonStr);
  
  if (error) {
    Serial.println("❌ JSON Parse Error: " + String(error.c_str()));
    return;
  }
  
  Serial.println("🤖 Processing ML Command...");
  
  // Process appliance commands
  if (doc.containsKey("appliances")) {
    JsonObject appliances_obj = doc["appliances"];
    
    for (int i = 0; i < NUM_APPLIANCES; i++) {
      String appName = appliances[i].name;
      if (appliances_obj.containsKey(appName)) {
        bool shouldRun = appliances_obj[appName]["should_run"];
        setApplianceStatus(i, shouldRun);
        
        if (appliances_obj[appName].containsKey("confidence")) {
          float confidence = appliances_obj[appName]["confidence"];
          Serial.println("📊 " + appName + ": " + (shouldRun ? "ON" : "OFF") + 
                        " (confidence: " + String(confidence * 100) + "%)");
        }
      }
    }
  }
  
  // Process system commands
  if (doc.containsKey("system")) {
    JsonObject system = doc["system"];
    if (system.containsKey("ml_control")) {
      mlControlEnabled = system["ml_control"];
      Serial.println("🤖 ML Control: " + String(mlControlEnabled ? "ENABLED" : "DISABLED"));
    }
  }
}

void processTextCommand(String command) {
  command.toLowerCase();
  
  if (command == "status") {
    printSystemStatus();
  } else if (command == "demo") {
    runDemoSequence();
  } else if (command == "reset") {
    resetAllAppliances();
  } else if (command.startsWith("set ")) {
    // Format: "set washer on" or "set dryer off"
    processSetCommand(command);
  } else {
    Serial.println("❓ Unknown command: " + command);
    Serial.println("Available commands: status, demo, reset, set <appliance> <on/off>");
  }
}

void processSetCommand(String command) {
  // Parse "set appliance on/off"
  int firstSpace = command.indexOf(' ', 4);
  if (firstSpace == -1) return;
  
  String appliance = command.substring(4, firstSpace);
  String state = command.substring(firstSpace + 1);
  
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].name == appliance) {
      bool newStatus = (state == "on" || state == "1" || state == "true");
      setApplianceStatus(i, newStatus);
      Serial.println("✅ " + appliance + " set to " + (newStatus ? "ON" : "OFF"));
      return;
    }
  }
  
  Serial.println("❌ Appliance not found: " + appliance);
}

void setApplianceStatus(int index, bool status) {
  if (index < 0 || index >= NUM_APPLIANCES) return;
  
  appliances[index].status = status;
  digitalWrite(appliances[index].ledPin, status ? HIGH : LOW);
  digitalWrite(appliances[index].relayPin, status ? HIGH : LOW);
  
  Serial.println((status ? "🟢 " : "🔴 ") + appliances[index].name + 
                " (" + String(appliances[index].power) + "kW)");
}

void printSystemStatus() {
  Serial.println("📊 === SYSTEM STATUS ===");
  Serial.println("Time: " + String(millis() / 1000) + "s");
  Serial.println("Grid Voltage: " + String(gridVoltage) + "V");
  Serial.println("Total Power: " + String(totalPower) + "kW");
  Serial.println("ML Control: " + String(mlControlEnabled ? "ENABLED" : "DISABLED"));
  Serial.println("");
  
  Serial.println("🏠 APPLIANCES:");
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    String status = appliances[i].status ? "ON " : "OFF";
    Serial.println("  " + appliances[i].name + ": " + status + 
                  " (" + String(appliances[i].power) + "kW)");
  }
  
  float totalActivePower = 0;
  int activeCount = 0;
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].status) {
      totalActivePower += appliances[i].power;
      activeCount++;
    }
  }
  
  Serial.println("");
  Serial.println("📈 SUMMARY:");
  Serial.println("Active Appliances: " + String(activeCount) + "/" + String(NUM_APPLIANCES));
  Serial.println("Expected Power: " + String(totalActivePower) + "kW");
  Serial.println("Cost per Hour: $" + String(totalActivePower * 0.15, 2));
  Serial.println("========================");
}

void runDemoSequence() {
  Serial.println("🎬 Running demo sequence...");
  
  // Reset all
  resetAllAppliances();
  delay(1000);
  
  // Sequential activation
  String sequence[] = {"washer", "dryer", "dishwasher", "ac", "water_heater", "ev_charger"};
  
  for (int i = 0; i < 6; i++) {
    for (int j = 0; j < NUM_APPLIANCES; j++) {
      if (appliances[j].name == sequence[i]) {
        setApplianceStatus(j, true);
        delay(1500);
        break;
      }
    }
  }
  
  delay(2000);
  
  // Turn off high power devices
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    if (appliances[i].power > 3.0) {
      setApplianceStatus(i, false);
      delay(500);
    }
  }
  
  Serial.println("✅ Demo sequence complete");
}

void resetAllAppliances() {
  Serial.println("🔄 Resetting all appliances...");
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    setApplianceStatus(i, false);
  }
}

void sendStatusUpdate() {
  // Create JSON status
  StaticJsonDocument<1024> status;
  status["timestamp"] = millis();
  status["voltage"] = gridVoltage;
  status["total_power"] = totalPower;
  status["ml_control"] = mlControlEnabled;
  
  JsonObject apps = status.createNestedObject("appliances");
  for (int i = 0; i < NUM_APPLIANCES; i++) {
    JsonObject app = apps.createNestedObject(appliances[i].name);
    app["status"] = appliances[i].status;
    app["power"] = appliances[i].power;
    app["led_pin"] = appliances[i].ledPin;
    app["relay_pin"] = appliances[i].relayPin;
  }
  
  String statusStr;
  serializeJson(status, statusStr);
  
  // Send via WebSocket
  webSocket.broadcastTXT(statusStr);
}

void webSocketEvent(uint8_t num, WStype_t type, uint8_t * payload, size_t length) {
  switch(type) {
    case WStype_DISCONNECTED:
      Serial.println("🔌 WebSocket Client Disconnected");
      break;
      
    case WStype_CONNECTED:
      Serial.println("🔌 WebSocket Client Connected");
      sendStatusUpdate();
      break;
      
    case WStype_TEXT:
      Serial.println("📨 WebSocket Message: " + String((char*)payload));
      parseJsonCommand(String((char*)payload));
      break;
      
    default:
      break;
  }
}

void setupWebServer() {
  // Serve status page
  server.on("/", HTTP_GET, [](AsyncWebServerRequest *request){
    String html = generateStatusHTML();
    request->send(200, "text/html", html);
  });
  
  // API endpoints
  server.on("/api/status", HTTP_GET, [](AsyncWebServerRequest *request){
    StaticJsonDocument<1024> status;
    // ... populate status
    String response;
    serializeJson(status, response);
    request->send(200, "application/json", response);
  });
  
  server.begin();
  Serial.println("🌐 Web server started at http://" + WiFi.softAPIP().toString());
}

String generateStatusHTML() {
  String html = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
    <title>Smart Grid ESP32 Controller</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial, sans-serif; background: #1a1a1a; color: #fff; margin: 0; padding: 20px; }
        .container { max-width: 800px; margin: 0 auto; }
        .header { text-align: center; margin-bottom: 30px; }
        .status-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; }
        .appliance-card { background: #333; border-radius: 10px; padding: 20px; text-align: center; }
        .appliance-card.active { background: #2d5a2d; }
        .power-display { font-size: 1.5em; margin: 20px 0; text-align: center; background: #2c3e50; padding: 20px; border-radius: 10px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 Smart Grid ESP32 Controller</h1>
            <p>Real-time appliance monitoring and control</p>
        </div>
        
        <div class="power-display">
            <div>Total Power: <span id="totalPower">0.0</span> kW</div>
            <div>Grid Voltage: <span id="gridVoltage">240</span> V</div>
        </div>
        
        <div class="status-grid" id="applianceGrid">
            <!-- Appliances will be populated by JavaScript -->
        </div>
    </div>
    
    <script>
        // WebSocket connection for real-time updates
        const ws = new WebSocket('ws://' + window.location.hostname + ':81');
        
        ws.onmessage = function(event) {
            const data = JSON.parse(event.data);
            updateDisplay(data);
        };
        
        function updateDisplay(data) {
            document.getElementById('totalPower').textContent = data.total_power.toFixed(1);
            document.getElementById('gridVoltage').textContent = data.voltage.toFixed(0);
            
            // Update appliance grid
            const grid = document.getElementById('applianceGrid');
            grid.innerHTML = '';
            
            for (const [name, app] of Object.entries(data.appliances)) {
                const card = document.createElement('div');
                card.className = 'appliance-card' + (app.status ? ' active' : '');
                card.innerHTML = `
                    <h3>${name.replace('_', ' ').toUpperCase()}</h3>
                    <div>Status: ${app.status ? 'ON' : 'OFF'}</div>
                    <div>Power: ${app.power} kW</div>
                    <div>LED Pin: ${app.led_pin}</div>
                    <div>Relay Pin: ${app.relay_pin}</div>
                `;
                grid.appendChild(card);
            }
        }
    </script>
</body>
</html>
)rawliteral";
  
  return html;
}
