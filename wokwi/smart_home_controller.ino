/*
  Smart Home Energy Controller for Wokwi Simulation
  Controls 6 LEDs representing smart home appliances based on serial commands
  
  LED Assignments:
  - Pin 2: FRIDGE (Non-shiftable)
  - Pin 3: TV (Non-shiftable) 
  - Pin 4: WASHING_MACHINE (Shiftable)
  - Pin 5: FAN (Shiftable)
  - Pin 6: MOBILE_CHARGER (Shiftable)
  - Pin 7: LIGHT (Shiftable)
  
  Command Format: "PIN:X:Y" where X is pin number (2-7) and Y is state (0/1)
  Examples: "PIN:2:1" turns on Fridge, "PIN:4:0" turns off Washing Machine
*/

// Pin definitions for appliances
const int FRIDGE_PIN = 2;
const int TV_PIN = 3;
const int WASHING_MACHINE_PIN = 4;
const int FAN_PIN = 5;
const int MOBILE_CHARGER_PIN = 6;
const int LIGHT_PIN = 7;

// Built-in LED for status indication
const int STATUS_LED = 13;

// Appliance states
bool applianceStates[8] = {false}; // Index 0-1 unused, 2-7 for pins

// Status variables
unsigned long lastCommandTime = 0;
unsigned long statusBlinkTime = 0;
bool statusLedState = false;
int commandCount = 0;

// Debug mode
bool debugMode = true;

void setup() {
  // Initialize serial communication
  Serial.begin(9600);
  
  // Initialize LED pins as outputs
  for (int pin = 2; pin <= 7; pin++) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
    applianceStates[pin] = false;
  }
  
  // Initialize status LED
  pinMode(STATUS_LED, OUTPUT);
  digitalWrite(STATUS_LED, LOW);
  
  // Welcome message
  Serial.println("Smart Home Energy Controller Ready");
  Serial.println("Appliance Mapping:");
  Serial.println("  Pin 2: FRIDGE");
  Serial.println("  Pin 3: TV");
  Serial.println("  Pin 4: WASHING_MACHINE");
  Serial.println("  Pin 5: FAN");
  Serial.println("  Pin 6: MOBILE_CHARGER");
  Serial.println("  Pin 7: LIGHT");
  Serial.println("Command format: PIN:X:Y (X=pin 2-7, Y=state 0/1)");
  Serial.println("Type 'STATUS' for appliance status");
  Serial.println("Type 'RESET' to turn off all appliances");
  Serial.println("Type 'TEST' to run LED test sequence");
  Serial.println("Ready for commands...");
}

void loop() {
  // Check for serial commands
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim(); // Remove whitespace
    
    if (command.length() > 0) {
      processCommand(command);
      lastCommandTime = millis();
      commandCount++;
    }
  }
  
  // Status LED blinking to show system is alive
  unsigned long currentTime = millis();
  if (currentTime - statusBlinkTime >= 1000) { // Blink every second
    statusLedState = !statusLedState;
    digitalWrite(STATUS_LED, statusLedState);
    statusBlinkTime = currentTime;
  }
  
  // Optional: Auto-report status every 30 seconds
  static unsigned long lastReport = 0;
  if (currentTime - lastReport >= 30000) {
    if (debugMode) {
      reportStatus();
    }
    lastReport = currentTime;
  }
}

void processCommand(String command) {
  command.toUpperCase(); // Make case-insensitive
  
  if (debugMode) {
    Serial.print("Received: ");
    Serial.println(command);
  }
  
  // Handle special commands
  if (command == "STATUS") {
    reportStatus();
    return;
  }
  
  if (command == "RESET") {
    resetAllAppliances();
    return;
  }
  
  if (command == "TEST") {
    runLedTest();
    return;
  }
  
  if (command == "DEBUG") {
    debugMode = !debugMode;
    Serial.print("Debug mode: ");
    Serial.println(debugMode ? "ON" : "OFF");
    return;
  }
  
  // Parse PIN command: PIN:X:Y
  if (command.startsWith("PIN:")) {
    int firstColon = command.indexOf(':');
    int secondColon = command.indexOf(':', firstColon + 1);
    
    if (firstColon != -1 && secondColon != -1) {
      String pinStr = command.substring(firstColon + 1, secondColon);
      String stateStr = command.substring(secondColon + 1);
      
      int pin = pinStr.toInt();
      int state = stateStr.toInt();
      
      if (isValidPin(pin) && (state == 0 || state == 1)) {
        setApplianceState(pin, state);
      } else {
        Serial.println("ERROR: Invalid pin (2-7) or state (0/1)");
      }
    } else {
      Serial.println("ERROR: Invalid command format. Use PIN:X:Y");
    }
  } else {
    Serial.println("ERROR: Unknown command. Use PIN:X:Y, STATUS, RESET, or TEST");
  }
}

bool isValidPin(int pin) {
  return (pin >= 2 && pin <= 7);
}

void setApplianceState(int pin, int state) {
  if (!isValidPin(pin)) {
    return;
  }
  
  bool newState = (state == 1);
  bool oldState = applianceStates[pin];
  
  // Update hardware
  digitalWrite(pin, newState ? HIGH : LOW);
  applianceStates[pin] = newState;
  
  // Report change
  String applianceName = getApplianceName(pin);
  
  if (newState != oldState) {
    Serial.print("APPLIANCE ");
    Serial.print(applianceName);
    Serial.print(" (Pin ");
    Serial.print(pin);
    Serial.print("): ");
    Serial.println(newState ? "ON" : "OFF");
    
    if (debugMode) {
      Serial.print("  Total active appliances: ");
      Serial.println(countActiveAppliances());
    }
  }
}

String getApplianceName(int pin) {
  switch (pin) {
    case 2: return "FRIDGE";
    case 3: return "TV";
    case 4: return "WASHING_MACHINE";
    case 5: return "FAN";
    case 6: return "MOBILE_CHARGER";
    case 7: return "LIGHT";
    default: return "UNKNOWN";
  }
}

int countActiveAppliances() {
  int count = 0;
  for (int pin = 2; pin <= 7; pin++) {
    if (applianceStates[pin]) {
      count++;
    }
  }
  return count;
}

void reportStatus() {
  Serial.println("=== APPLIANCE STATUS ===");
  Serial.print("System uptime: ");
  Serial.print(millis() / 1000);
  Serial.println(" seconds");
  Serial.print("Commands processed: ");
  Serial.println(commandCount);
  
  int activeCount = 0;
  for (int pin = 2; pin <= 7; pin++) {
    String status = applianceStates[pin] ? "ON " : "OFF";
    String name = getApplianceName(pin);
    
    Serial.print("  Pin ");
    Serial.print(pin);
    Serial.print(" (");
    Serial.print(name);
    Serial.print("): ");
    Serial.println(status);
    
    if (applianceStates[pin]) {
      activeCount++;
    }
  }
  
  Serial.print("Total active: ");
  Serial.print(activeCount);
  Serial.print("/6 appliances");
  
  if (activeCount > 0) {
    Serial.print(" (");
    Serial.print((activeCount * 100) / 6);
    Serial.print("% utilization)");
  }
  Serial.println();
  Serial.println("========================");
}

void resetAllAppliances() {
  Serial.println("Resetting all appliances to OFF...");
  
  for (int pin = 2; pin <= 7; pin++) {
    digitalWrite(pin, LOW);
    applianceStates[pin] = false;
  }
  
  Serial.println("All appliances turned OFF");
  reportStatus();
}

void runLedTest() {
  Serial.println("Running LED test sequence...");
  
  // Turn off all first
  for (int pin = 2; pin <= 7; pin++) {
    digitalWrite(pin, LOW);
  }
  delay(500);
  
  // Test each LED individually
  for (int pin = 2; pin <= 7; pin++) {
    String name = getApplianceName(pin);
    Serial.print("Testing ");
    Serial.print(name);
    Serial.print(" (Pin ");
    Serial.print(pin);
    Serial.println(")");
    
    digitalWrite(pin, HIGH);
    delay(800);
    digitalWrite(pin, LOW);
    delay(300);
  }
  
  // Flash all together
  Serial.println("Testing all appliances together...");
  for (int i = 0; i < 3; i++) {
    for (int pin = 2; pin <= 7; pin++) {
      digitalWrite(pin, HIGH);
    }
    delay(500);
    
    for (int pin = 2; pin <= 7; pin++) {
      digitalWrite(pin, LOW);
    }
    delay(500);
  }
  
  // Restore original states
  for (int pin = 2; pin <= 7; pin++) {
    digitalWrite(pin, applianceStates[pin] ? HIGH : LOW);
  }
  
  Serial.println("LED test completed");
}

// Utility function to simulate load patterns (for demonstration)
void simulateEveningPeakLoad() {
  // Turn on typical evening appliances
  setApplianceState(FRIDGE_PIN, 1);     // Fridge always on
  setApplianceState(TV_PIN, 1);         // TV on in evening
  setApplianceState(LIGHT_PIN, 1);      // Lights on
  setApplianceState(FAN_PIN, 1);        // Fan on if warm
  
  Serial.println("Simulated evening peak load pattern");
}

void simulateNightLowLoad() {
  // Turn off most appliances except essential ones
  setApplianceState(FRIDGE_PIN, 1);          // Fridge stays on
  setApplianceState(TV_PIN, 0);              // TV off
  setApplianceState(LIGHT_PIN, 0);           // Lights off
  setApplianceState(FAN_PIN, 0);             // Fan off
  setApplianceState(MOBILE_CHARGER_PIN, 1);  // Phone charging overnight
  
  Serial.println("Simulated night low load pattern");
}

// Emergency stop function (called if needed)
void emergencyStop() {
  Serial.println("EMERGENCY STOP - Turning off all appliances");
  resetAllAppliances();
  
  // Flash status LED rapidly
  for (int i = 0; i < 10; i++) {
    digitalWrite(STATUS_LED, HIGH);
    delay(100);
    digitalWrite(STATUS_LED, LOW);
    delay(100);
  }
}