/*
  ESP32 Smart Home Energy Controller for Wokwi Simulation
  
  Features:
  - 6 PWM-controlled LEDs representing smart home appliances
  - Serial communication with Python energy scheduler
  - Real-time power monitoring simulation
  - WiFi-ready for IoT integration
  - Status display on OLED/LCD
  
  Hardware:
  - ESP32 DevKit
  - 6 LEDs with resistors (representing appliances)
  - Optional: OLED display for status
  - Optional: Sensors (temperature, current)
  
  PWM Pins (LED Channel assignments):
  - GPIO 2:  FRIDGE (Non-shiftable)     - Channel 0
  - GPIO 4:  TV (Non-shiftable)         - Channel 1
  - GPIO 5:  WASHING_MACHINE (Shiftable) - Channel 2
  - GPIO 18: FAN (Shiftable)            - Channel 3
  - GPIO 19: MOBILE_CHARGER (Shiftable) - Channel 4
  - GPIO 21: LIGHT (Shiftable)          - Channel 5
  
  Command Format: 
  - "PWM:PIN:DUTY" - Set PWM duty cycle (0-255)
  - "STATUS" - Get system status
  - "RESET" - Reset all appliances
  
  Examples: 
  - "PWM:2:255" - Fridge at 100% power
  - "PWM:18:128" - Fan at 50% speed
  - "PWM:21:64" - Light at 25% brightness
*/

#include <WiFi.h>
#include <ArduinoJson.h>

// Pin definitions for appliances (ESP32 compatible)
const int FRIDGE_PIN = 2;      // GPIO 2
const int TV_PIN = 4;          // GPIO 4
const int WASHING_MACHINE_PIN = 5;  // GPIO 5
const int FAN_PIN = 18;        // GPIO 18
const int MOBILE_CHARGER_PIN = 19;  // GPIO 19
const int LIGHT_PIN = 21;      // GPIO 21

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

// Built-in LED for status
const int STATUS_LED = 2;  // ESP32 built-in LED

// Appliance state structure
struct Appliance {
  String name;
  int pin;
  int channel;
  int currentDuty;
  float powerConsumption; // Watts at full power
  bool isShiftable;
};

// Initialize appliances
Appliance appliances[6] = {
  {"FRIDGE", FRIDGE_PIN, FRIDGE_CHANNEL, 0, 150.0, false},
  {"TV", TV_PIN, TV_CHANNEL, 0, 120.0, false},
  {"WASHING_MACHINE", WASHING_MACHINE_PIN, WASHING_MACHINE_CHANNEL, 0, 800.0, true},
  {"FAN", FAN_PIN, FAN_CHANNEL, 0, 75.0, true},
  {"MOBILE_CHARGER", MOBILE_CHARGER_PIN, MOBILE_CHARGER_CHANNEL, 0, 25.0, true},
  {"LIGHT", LIGHT_PIN, LIGHT_CHANNEL, 0, 60.0, true}
};

// System status
unsigned long lastCommandTime = 0;
unsigned long statusUpdateTime = 0;
int commandCount = 0;
float totalPowerConsumption = 0.0;
bool systemActive = false;

// Communication buffer
String inputBuffer = "";
bool commandComplete = false;

void setup() {
  // Initialize serial communication
  Serial.begin(115200);
  Serial.println("\n=== ESP32 Smart Home Energy Controller ===");
  Serial.println("Initializing system...");
  
  // Initialize PWM for all appliances
  for (int i = 0; i < 6; i++) {
    ledcSetup(appliances[i].channel, PWM_FREQ, PWM_RESOLUTION);
    ledcAttachPin(appliances[i].pin, appliances[i].channel);
    ledcWrite(appliances[i].channel, 0); // Start with all appliances off
    
    Serial.println("Initialized " + appliances[i].name + " on pin " + 
                   String(appliances[i].pin) + " (Channel " + String(appliances[i].channel) + ")");
  }
  
  // Initialize status LED
  pinMode(STATUS_LED, OUTPUT);
  digitalWrite(STATUS_LED, LOW);
  
  Serial.println("System ready! Waiting for commands...");
  Serial.println("Command format: PWM:PIN:DUTY (duty 0-255)");
  Serial.println("Other commands: STATUS, RESET, HELP");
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
  
  // Update system status periodically
  if (millis() - statusUpdateTime > 5000) { // Every 5 seconds
    updateSystemStatus();
    statusUpdateTime = millis();
  }
  
  // Blink status LED to show system is alive
  if (millis() % 1000 < 500) {
    digitalWrite(STATUS_LED, HIGH);
  } else {
    digitalWrite(STATUS_LED, LOW);
  }
  
  delay(10); // Small delay for stability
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
  
  Serial.println("\nAppliance Status:");
  for (int i = 0; i < 6; i++) {
    float powerPercent = (float)appliances[i].currentDuty / 255.0;
    float currentPower = appliances[i].powerConsumption * powerPercent;
    String status = appliances[i].currentDuty > 0 ? "ON" : "OFF";
    String shiftable = appliances[i].isShiftable ? "Shiftable" : "Non-shiftable";
    
    Serial.println("  " + appliances[i].name + " (Pin " + String(appliances[i].pin) + 
                   "): " + status + " - " + String(appliances[i].currentDuty) + 
                   "/255 (" + String(powerPercent * 100, 1) + "%) - " + 
                   String(currentPower, 1) + "W [" + shiftable + "]");
  }
  
  // Send JSON status for easy parsing
  Serial.println("\n=== JSON STATUS ===");
  StaticJsonDocument<1024> jsonDoc;
  jsonDoc["uptime"] = millis() / 1000;
  jsonDoc["commands"] = commandCount;
  jsonDoc["totalPower"] = totalPowerConsumption;
  jsonDoc["systemActive"] = systemActive;
  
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
  }
  
  String jsonString;
  serializeJson(jsonDoc, jsonString);
  Serial.println(jsonString);
  Serial.println("===================\n");
}

void resetAllAppliances() {
  Serial.println("Resetting all appliances...");
  
  for (int i = 0; i < 6; i++) {
    appliances[i].currentDuty = 0;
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
                 "W | Active: " + String(systemActive ? "YES" : "NO") + 
                 " | Uptime: " + String(millis() / 1000) + "s");
}

void printHelp() {
  Serial.println("\n=== COMMAND HELP ===");
  Serial.println("PWM:PIN:DUTY - Set appliance PWM (duty 0-255)");
  Serial.println("  Example: PWM:18:128 (Fan at 50%)");
  Serial.println("STATUS - Get detailed system status");
  Serial.println("RESET  - Turn off all appliances");
  Serial.println("HELP   - Show this help");
  Serial.println("\nAvailable Pins:");
  for (int i = 0; i < 6; i++) {
    Serial.println("  Pin " + String(appliances[i].pin) + ": " + 
                   appliances[i].name + " (" + 
                   String(appliances[i].powerConsumption, 0) + "W max)");
  }
  Serial.println("====================\n");
}