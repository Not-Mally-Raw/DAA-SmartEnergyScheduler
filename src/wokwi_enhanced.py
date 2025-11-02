"""
🚀 ENHANCED WOKWI ESP32 INTEGRATION 🚀
Complete hardware simulation with all 6 appliances, relay modules, and bidirectional communication
"""

import json
import requests
import serial
import time
from datetime import datetime
import threading

class WokwiESP32Controller:
    def __init__(self):
        """Initialize the Wokwi ESP32 controller"""
        self.project_id = None
        self.serial_port = None
        self.is_connected = False
        
        # Appliance configuration
        self.appliances = {
            'washer': {'pin': 2, 'relay_pin': 22, 'power': 2.5, 'status': False},
            'dryer': {'pin': 4, 'relay_pin': 23, 'power': 3.0, 'status': False},
            'dishwasher': {'pin': 5, 'relay_pin': 21, 'power': 1.8, 'status': False},
            'ac': {'pin': 18, 'relay_pin': 19, 'power': 4.0, 'status': False},
            'water_heater': {'pin': 16, 'relay_pin': 17, 'power': 2.8, 'status': False},
            'ev_charger': {'pin': 25, 'relay_pin': 26, 'power': 7.2, 'status': False}
        }
        
        # Power monitoring
        self.power_sensor_pin = 34
        self.voltage_sensor_pin = 35
        
    def generate_esp32_firmware(self):
        """Generate complete ESP32 firmware code"""
        
        firmware_code = '''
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
    String command = Serial.readStringUntil('\\n');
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
'''
        
        return firmware_code
    
    def generate_wokwi_diagram(self):
        """Generate Wokwi circuit diagram JSON"""
        
        diagram = {
            "version": 1,
            "author": "Smart Grid ML System",
            "editor": "wokwi",
            "parts": [
                {
                    "type": "wokwi-esp32-devkit-v1",
                    "id": "esp32",
                    "top": 0,
                    "left": 0,
                    "attrs": {}
                }
            ],
            "connections": [],
            "dependencies": {}
        }
        
        # Add appliances with LEDs and relays
        y_offset = 100
        for i, (name, config) in enumerate(self.appliances.items()):
            # LED for status indication
            led_id = f"led_{name}"
            diagram["parts"].append({
                "type": "wokwi-led",
                "id": led_id,
                "top": y_offset + (i * 60),
                "left": 300,
                "attrs": {"color": "green"}
            })
            
            # Resistor for LED
            resistor_id = f"r_{name}"
            diagram["parts"].append({
                "type": "wokwi-resistor",
                "id": resistor_id,
                "top": y_offset + (i * 60),
                "left": 350,
                "attrs": {"value": "220"}
            })
            
            # Relay module
            relay_id = f"relay_{name}"
            diagram["parts"].append({
                "type": "wokwi-relay-module",
                "id": relay_id,
                "top": y_offset + (i * 60),
                "left": 450,
                "attrs": {}
            })
            
            # Connect LED
            diagram["connections"].extend([
                ["esp32:D" + str(config['pin']), f"{resistor_id}:1", "green", []],
                [f"{resistor_id}:2", f"{led_id}:A", "green", []],
                [f"{led_id}:C", "esp32:GND.1", "black", []]
            ])
            
            # Connect relay
            diagram["connections"].extend([
                ["esp32:D" + str(config['relay_pin']), f"{relay_id}:IN", "blue", []],
                [f"{relay_id}:VCC", "esp32:3V3", "red", []],
                [f"{relay_id}:GND", "esp32:GND.2", "black", []]
            ])
        
        # Add power monitoring sensors
        diagram["parts"].extend([
            {
                "type": "wokwi-analog-joystick",
                "id": "power_sensor",
                "top": 500,
                "left": 300,
                "attrs": {}
            },
            {
                "type": "wokwi-potentiometer",
                "id": "voltage_sensor",
                "top": 500,
                "left": 450,
                "attrs": {"value": "50000"}
            }
        ])
        
        # Connect sensors
        diagram["connections"].extend([
            ["esp32:A0", "power_sensor:VRX", "yellow", []],
            ["esp32:A3", "voltage_sensor:SIG", "orange", []],
            ["power_sensor:+5V", "esp32:VIN", "red", []],
            ["power_sensor:GND", "esp32:GND.3", "black", []],
            ["voltage_sensor:VCC", "esp32:3V3", "red", []],
            ["voltage_sensor:GND", "esp32:GND.4", "black", []]
        ])
        
        return json.dumps(diagram, indent=2)
    
    def generate_platformio_config(self):
        """Generate PlatformIO configuration"""
        
        config = '''
[env:esp32dev]
platform = espressif32
board = esp32dev
framework = arduino

; Library dependencies
lib_deps = 
    bblanchon/ArduinoJson@^6.21.3
    links2004/WebSockets@^2.4.1
    me-no-dev/ESPAsyncWebServer@^1.2.3
    me-no-dev/AsyncTCP@^1.1.1

; Build settings
monitor_speed = 115200
upload_speed = 921600

; Enable serial monitoring
monitor_filters = 
    esp32_exception_decoder
    time

; Custom build flags
build_flags = 
    -DCORE_DEBUG_LEVEL=3
    -DARDUINO_USB_CDC_ON_BOOT=1
'''
        
        return config
    
    def create_wokwi_project(self):
        """Create complete Wokwi project files"""
        
        # Generate firmware
        firmware = self.generate_esp32_firmware()
        
        # Generate diagram
        diagram = self.generate_wokwi_diagram()
        
        # Generate PlatformIO config
        platformio_config = self.generate_platformio_config()
        
        # Save files
        files = {
            'sketch.ino': firmware,
            'diagram.json': diagram,
            'platformio.ini': platformio_config
        }
        
        return files
    
    def send_ml_commands(self, predictions):
        """Send ML predictions to ESP32"""
        
        command = {
            "timestamp": datetime.now().isoformat(),
            "source": "ml_model",
            "appliances": {}
        }
        
        for appliance, prediction in predictions.items():
            if appliance in self.appliances:
                command["appliances"][appliance] = {
                    "should_run": prediction.get('should_run', False),
                    "confidence": prediction.get('confidence', 0.5),
                    "power": self.appliances[appliance]['power']
                }
        
        # Send via serial if connected
        if self.serial_port and self.is_connected:
            try:
                command_str = json.dumps(command) + '\\n'
                self.serial_port.write(command_str.encode())
                print(f"📡 Sent to ESP32: {command_str.strip()}")
            except Exception as e:
                print(f"❌ Serial send error: {e}")
        
        return command
    
    def connect_serial(self, port='/dev/ttyUSB0', baudrate=115200):
        """Connect to ESP32 via serial"""
        try:
            self.serial_port = serial.Serial(port, baudrate, timeout=1)
            self.is_connected = True
            print(f"✅ Connected to ESP32 on {port}")
            
            # Start monitoring thread
            monitor_thread = threading.Thread(target=self._monitor_serial)
            monitor_thread.daemon = True
            monitor_thread.start()
            
        except Exception as e:
            print(f"❌ Failed to connect to ESP32: {e}")
            self.is_connected = False
    
    def _monitor_serial(self):
        """Monitor ESP32 serial output"""
        while self.is_connected and self.serial_port:
            try:
                if self.serial_port.in_waiting:
                    response = self.serial_port.readline().decode().strip()
                    if response:
                        print(f"📱 ESP32: {response}")
            except Exception as e:
                print(f"❌ Serial monitoring error: {e}")
                break

def demo_wokwi_integration():
    """Demonstration of Wokwi ESP32 integration"""
    print("🚀 Starting Enhanced Wokwi ESP32 Integration Demo...")
    
    # Create controller
    controller = WokwiESP32Controller()
    
    # Generate project files
    print("📁 Generating Wokwi project files...")
    files = controller.create_wokwi_project()
    
    # Save files locally
    import os
    project_dir = "wokwi_esp32_project"
    os.makedirs(project_dir, exist_ok=True)
    
    for filename, content in files.items():
        filepath = os.path.join(project_dir, filename)
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"✅ Saved: {filepath}")
    
    print(f"\\n🎯 Wokwi Project Created in: {project_dir}/")
    print("📋 To use:")
    print("1. Go to https://wokwi.com/projects/new/esp32")
    print("2. Copy sketch.ino content to main file")
    print("3. Upload diagram.json for circuit layout")
    print("4. Run simulation!")
    
    # Simulate ML commands
    print("\\n🤖 Simulating ML predictions...")
    
    demo_predictions = [
        {'washer': {'should_run': True, 'confidence': 0.85}},
        {'dryer': {'should_run': True, 'confidence': 0.92}},
        {'ac': {'should_run': False, 'confidence': 0.78}},
        {'ev_charger': {'should_run': True, 'confidence': 0.95}}
    ]
    
    for i, predictions in enumerate(demo_predictions):
        print(f"\\n📡 ML Command {i+1}:")
        command = controller.send_ml_commands(predictions)
        print(json.dumps(command, indent=2))
        time.sleep(1)

if __name__ == "__main__":
    demo_wokwi_integration()