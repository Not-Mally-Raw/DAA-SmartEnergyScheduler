# Smart Home Energy Controller - Wokwi Project

This Wokwi project simulates a smart home energy management system with 6 appliances controlled via LEDs.

## Circuit Components

- **Arduino UNO**: Main controller
- **6 LEDs**: Represent smart home appliances
- **6 Resistors (220Ω)**: Current limiting for LEDs
- **Breadboard connections**: Power and ground distribution

## LED Assignments

| Pin | Appliance | Color | Type |
|-----|-----------|-------|------|
| 2 | FRIDGE | Blue | Non-shiftable |
| 3 | TV | Red | Non-shiftable |
| 4 | WASHING_MACHINE | Green | Shiftable |
| 5 | FAN | Yellow | Shiftable |
| 6 | MOBILE_CHARGER | Orange | Shiftable |
| 7 | LIGHT | White | Shiftable |

## How to Use

1. **Load the Project**:
   - Open [Wokwi.com](https://wokwi.com)
   - Create new Arduino UNO project
   - Copy the contents of `smart_home_controller.ino` to the code editor
   - Copy the contents of `diagram.json` to replace the default circuit

2. **Start Simulation**:
   - Click the green "Start Simulation" button
   - Open the Serial Monitor (bottom panel)
   - You should see the welcome message and appliance mappings

3. **Test Commands**:
   - Type `STATUS` to see current appliance states
   - Type `TEST` to run LED test sequence
   - Type `PIN:2:1` to turn on the fridge (LED on pin 2)
   - Type `PIN:2:0` to turn off the fridge
   - Type `RESET` to turn off all appliances

4. **Connect to Python Host**:
   - Run the Python host controller: `python src/main.py`
   - The Python script will send commands to control the LEDs based on the energy schedule

## Serial Commands

| Command | Description | Example |
|---------|-------------|---------|
| `PIN:X:Y` | Control pin X (2-7), state Y (0/1) | `PIN:4:1` |
| `STATUS` | Show all appliance states | - |
| `RESET` | Turn off all appliances | - |
| `TEST` | Run LED test sequence | - |
| `DEBUG` | Toggle debug mode | - |

## Visual Feedback

- **LEDs ON**: Appliance is currently running
- **LEDs OFF**: Appliance is currently off
- **Built-in LED (Pin 13)**: Blinks to show system is alive
- **Serial Monitor**: Shows command responses and status updates

## Integration with Python

The Arduino receives scheduling commands from the Python host controller and controls the LEDs accordingly. This provides real-time visual feedback of the energy scheduling decisions.

## Troubleshooting

1. **No response to commands**:
   - Check serial connection
   - Verify baud rate (9600)
   - Ensure Wokwi simulation is running

2. **LEDs not working**:
   - Check circuit connections
   - Verify pin assignments in code
   - Run `TEST` command to check all LEDs

3. **Serial communication issues**:
   - Restart Wokwi simulation
   - Check COM port in Python script
   - Verify serial port permissions

## Circuit Diagram

```
Arduino UNO
     |
     ├── Pin 2 ──[220Ω]── LED (Blue) ── GND
     ├── Pin 3 ──[220Ω]── LED (Red) ── GND
     ├── Pin 4 ──[220Ω]── LED (Green) ── GND
     ├── Pin 5 ──[220Ω]── LED (Yellow) ── GND
     ├── Pin 6 ──[220Ω]── LED (Orange) ── GND
     └── Pin 7 ──[220Ω]── LED (White) ── GND
```

This simulation demonstrates real-time IoT control of smart home appliances based on optimized energy scheduling algorithms.