# Hardware Integration Guide
## ESP32 + Wokwi + PlatformIO Setup for SmartEnergyScheduler

This guide explains how to integrate the SmartEnergyScheduler with ESP32 hardware using Wokwi simulation and PlatformIO for development.

## 🎯 Overview

The SmartEnergyScheduler now supports multiple hardware integration methods:

1. **Wokwi Simulation** - Online ESP32 simulation with visual hardware
2. **PlatformIO** - Local development with real ESP32 hardware  
3. **Serial Communication** - Direct USB/serial connection
4. **WiFi/HTTP API** - Wireless control via ESP32 web server
5. **Mock Mode** - Software simulation for development

## 🛠️ Quick Start

### 1. Test with Mock Hardware (No Hardware Required)

```bash
cd SmartEnergyScheduler
streamlit run src/dashboard.py
```

1. Go to sidebar → Enable Hardware Control
2. Click "Connect Hardware" → Will use mock mode
3. Test appliances in "Hardware Test Controls"

### 2. Wokwi Online Simulation

1. Visit [Wokwi.com](https://wokwi.com)
2. Create new ESP32 project
3. Copy contents from `wokwi/esp32_smart_home.ino`
4. Copy wiring from `wokwi/esp32_diagram.json`
5. Run simulation
6. In dashboard: Enable Hardware Control → Connect Hardware

### 3. PlatformIO Development

```bash
# Install PlatformIO
pip install platformio

# Create project
mkdir esp32_smart_home
cd esp32_smart_home
pio project init --board esp32dev

# Copy files
cp ../platformio_project/platformio.ini .
cp ../platformio_project/src/main.cpp src/
cp -r ../platformio_project/lib .

# Build and upload
pio run --target upload

# Monitor serial output
pio device monitor
```

## 📡 Hardware Features

### Supported Appliances

| Appliance | GPIO Pin | Max Power | PWM Control | Shiftable |
|-----------|----------|-----------|-------------|-----------|
| FRIDGE | 2 | 150W | ✓ | ✗ |
| TV | 4 | 120W | ✓ | ✗ |
| WASHING_MACHINE | 5 | 800W | ✓ | ✓ |
| FAN | 18 | 75W | ✓ | ✓ |
| MOBILE_CHARGER | 19 | 25W | ✓ | ✓ |
| LIGHT | 21 | 60W | ✓ | ✓ |

### Communication Protocol

The system uses JSON over serial for ESP32 communication:

```json
// Command to ESP32
{"command": "PWM", "pin": 18, "duty": 128}

// Status from ESP32
{
  "uptime": 12345,
  "totalPower": 245.5,
  "systemActive": true,
  "appliances": [
    {
      "name": "FAN",
      "pin": 18,
      "duty": 128,
      "power": 37.5,
      "powerPercent": 50.0,
      "maxPower": 75.0,
      "isShiftable": true
    }
  ],
  "sensors": {
    "temperature": 25.4,
    "humidity": 52.1,
    "voltage": 230.2,
    "current": 1.07
  }
}
```

## 🔧 Connection Methods

### Auto-Detection (Recommended)

The hardware interface automatically tries connection methods in order:

1. **WiFi** - Checks common ESP32 IP addresses
2. **Serial** - Scans available COM/USB ports  
3. **Mock** - Falls back to simulation mode

### Manual Connection

```python
from hardware_interface import HardwareInterface

# Specific modes
hw = HardwareInterface(mode="wifi")     # WiFi only
hw = HardwareInterface(mode="serial")   # Serial only
hw = HardwareInterface(mode="wokwi")    # Wokwi simulation
hw = HardwareInterface(mode="mock")     # Mock mode

hw.connect()
```

## 🌐 WiFi Setup

For wireless operation, the ESP32 creates a web server:

### Access Points
- **Station Mode**: Connects to your WiFi network
- **AP Mode**: Creates "SmartHome-ESP32" hotspot (IP: 192.168.4.1)

### API Endpoints
- `GET /api/status` - Get system status
- `POST /api/control` - Control appliances
- `POST /api/reset` - Reset all appliances
- `GET /api/sensors` - Get sensor readings

### Example WiFi Usage

```bash
# Check status
curl http://192.168.1.100/api/status

# Control appliance
curl -X POST http://192.168.1.100/api/control \
  -d "pin=18&duty=128"

# Reset all
curl -X POST http://192.168.1.100/api/reset
```

## 📊 Dashboard Integration

### Hardware Status Panel

When hardware is connected, the dashboard shows:

- **Connection Mode**: WiFi, Serial, or Mock
- **System Status**: Active power consumption
- **Sensor Readings**: Temperature, humidity, voltage, current
- **Appliance States**: Real-time power levels
- **Emergency Stop**: Immediate shutdown

### Real-time Monitoring

The system continuously monitors:
- Appliance power consumption
- Environmental sensors
- System health
- Communication status

## 🚨 Troubleshooting

### Common Issues

#### "Hardware interface not available"
```bash
# Install required dependencies
pip install pyserial requests
```

#### "Failed to connect to hardware"
- Check USB cable connection
- Verify ESP32 is programmed with correct firmware
- Try different COM port (Windows) or /dev/tty* (Linux/Mac)
- Check WiFi network settings

#### "GPIO initialization failed" 
- This is expected on non-Raspberry Pi systems
- Hardware interface will automatically use mock mode
- No impact on functionality

### Serial Port Detection

**Windows**: COM1, COM2, ... COM20
**Linux**: /dev/ttyUSB0, /dev/ttyACM0
**macOS**: /dev/cu.usbserial-*, /dev/cu.SLAB_USBtoUART

### WiFi Network Issues

1. Check ESP32 serial output for IP address
2. Try AP mode (192.168.4.1)
3. Verify network connectivity
4. Check firewall settings

## 🔒 Safety Features

### Emergency Stop
- **Dashboard Button**: Immediate shutdown via UI
- **Hardware Watchdog**: Auto-reset if communication lost
- **Power Limits**: Prevents over-consumption
- **Sensor Monitoring**: Temperature and voltage limits

### Failsafe Operations
- Default to OFF state on startup
- Communication timeout handling
- Invalid command rejection
- Graceful error recovery

## 📈 Performance

### Typical Specifications
- **Update Rate**: 10Hz (100ms intervals)
- **Serial Baud**: 115200 bps
- **WiFi Range**: 50-100m (depending on environment)
- **Response Time**: <50ms for commands
- **Power Accuracy**: ±5% of reading

### Resource Usage
- **ESP32 Memory**: ~50KB RAM, ~200KB Flash
- **Python Dashboard**: ~100MB RAM
- **Network Traffic**: <1KB/s continuous

## 🎓 Educational Use

This project demonstrates:

- **IoT Communication**: Serial, WiFi, HTTP protocols
- **Real-time Control**: PWM, sensor monitoring
- **Energy Management**: Load scheduling, optimization
- **Web Technologies**: REST APIs, JSON data exchange
- **Embedded Programming**: ESP32, Arduino framework
- **System Integration**: Hardware/software interfaces

## 📝 Development Notes

### Code Structure
```
SmartEnergyScheduler/
├── src/
│   ├── dashboard.py           # Main Streamlit dashboard
│   ├── hardware_interface.py  # Hardware abstraction layer
│   └── ...
├── wokwi/
│   ├── esp32_smart_home.ino   # ESP32 firmware
│   └── esp32_diagram.json     # Wokwi wiring diagram
└── platformio_project/
    ├── platformio.ini         # PlatformIO configuration
    ├── src/main.cpp          # C++ firmware source
    └── lib/                  # External libraries
```

### Adding New Appliances

1. Update `hardware_interface.py` appliances dictionary
2. Add pin assignment in ESP32 firmware
3. Update Wokwi diagram with new components
4. Test with hardware interface

### Extending Communication

The modular design allows easy addition of:
- New communication protocols (Bluetooth, LoRa)
- Additional sensors (current, power meters)
- Different hardware platforms (Arduino, Raspberry Pi)
- Cloud integration (MQTT, AWS IoT)

## 🌟 Next Steps

1. **Test Hardware**: Start with Wokwi simulation
2. **Build Circuit**: Use breadboard with LEDs as load simulation
3. **Deploy Firmware**: Flash ESP32 with PlatformIO
4. **Monitor Dashboard**: Watch real-time energy optimization
5. **Optimize Performance**: Tune algorithms based on real data

Happy building! 🚀