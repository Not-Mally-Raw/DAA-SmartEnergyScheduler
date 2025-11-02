"""
Hardware Communication Module for SmartEnergyScheduler

Interfaces with:
1. Wokwi simulation via serial
2. Real ESP32 hardware via serial/WiFi
3. Mock simulation for development

Features:
- Serial communication with ESP32
- WiFi/HTTP API integration
- Real-time hardware monitoring
- Appliance control with PWM
- Sensor data collection
"""

import serial
import json
import time
import threading
import queue
import requests
from typing import Dict, List, Optional, Tuple
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class HardwareInterface:
    """Main hardware interface supporting multiple connection types"""
    
    def __init__(self, mode: str = "auto"):
        """
        Initialize hardware interface
        
        Args:
            mode: Connection mode - "serial", "wifi", "wokwi", "mock", or "auto"
        """
        self.mode = mode
        self.connected = False
        self.serial_port = None
        self.wifi_ip = None
        self.command_queue = queue.Queue()
        self.response_queue = queue.Queue()
        self.status_data = {}
        self.running = False
        
        # Appliance definitions (matching ESP32 code)
        self.appliances = {
            'FRIDGE': {'pin': 2, 'max_power': 150.0, 'shiftable': False},
            'TV': {'pin': 4, 'max_power': 120.0, 'shiftable': False},
            'WASHING_MACHINE': {'pin': 5, 'max_power': 800.0, 'shiftable': True},
            'FAN': {'pin': 18, 'max_power': 75.0, 'shiftable': True},
            'MOBILE_CHARGER': {'pin': 19, 'max_power': 25.0, 'shiftable': True},
            'LIGHT': {'pin': 21, 'max_power': 60.0, 'shiftable': True}
        }
        
        self.appliance_states = {name: 0 for name in self.appliances.keys()}
        self.sensor_data = {
            'temperature': 25.0,
            'humidity': 50.0,
            'voltage': 230.0,
            'current': 0.0,
            'total_power': 0.0
        }
        
        logger.info(f"Initialized HardwareInterface in {mode} mode")
    
    def connect(self) -> bool:
        """Connect to hardware based on selected mode"""
        
        if self.mode == "auto":
            # Try connection methods in order
            if self._try_wifi_connection():
                self.mode = "wifi"
            elif self._try_serial_connection():
                self.mode = "serial"
            else:
                self.mode = "mock"
                logger.warning("No hardware found, using mock mode")
        
        elif self.mode == "wifi":
            self.connected = self._try_wifi_connection()
        elif self.mode == "serial" or self.mode == "wokwi":
            self.connected = self._try_serial_connection()
        elif self.mode == "mock":
            self.connected = True
            logger.info("Using mock hardware simulation")
        
        if self.connected:
            self.running = True
            self._start_communication_thread()
            logger.info(f"Connected to hardware via {self.mode}")
        
        return self.connected
    
    def _try_wifi_connection(self) -> bool:
        """Try to connect via WiFi"""
        # Common ESP32 IP addresses to try
        ip_addresses = [
            "192.168.1.100",
            "192.168.4.1",  # AP mode
            "10.0.0.100"
        ]
        
        for ip in ip_addresses:
            try:
                response = requests.get(f"http://{ip}/api/status", timeout=2)
                if response.status_code == 200:
                    self.wifi_ip = ip
                    logger.info(f"Found ESP32 at {ip}")
                    return True
            except requests.RequestException:
                continue
        
        return False
    
    def _try_serial_connection(self) -> bool:
        """Try to connect via serial"""
        # Common serial ports to try
        import platform
        system = platform.system()
        
        if system == "Darwin":  # macOS
            ports = [f"/dev/cu.usbserial-{i:04d}" for i in range(10)]
            ports.extend([f"/dev/cu.SLAB_USBtoUART", "/dev/cu.usbmodem*"])
        elif system == "Linux":
            ports = [f"/dev/ttyUSB{i}" for i in range(10)]
            ports.extend([f"/dev/ttyACM{i}" for i in range(10)])
        else:  # Windows
            ports = [f"COM{i}" for i in range(1, 20)]
        
        for port in ports:
            try:
                ser = serial.Serial(port, 115200, timeout=1)
                time.sleep(2)  # Wait for ESP32 to initialize
                
                # Test communication
                ser.write(b"STATUS\n")
                time.sleep(1)
                response = ser.read_all().decode('utf-8', errors='ignore')
                
                if "ESP32" in response or "Smart Home" in response:
                    self.serial_port = ser
                    logger.info(f"Connected to ESP32 on {port}")
                    return True
                else:
                    ser.close()
            except (serial.SerialException, Exception) as e:
                continue
        
        return False
    
    def _start_communication_thread(self):
        """Start background communication thread"""
        self.comm_thread = threading.Thread(target=self._communication_loop, daemon=True)
        self.comm_thread.start()
    
    def _communication_loop(self):
        """Main communication loop"""
        while self.running:
            try:
                # Send queued commands
                while not self.command_queue.empty():
                    command = self.command_queue.get_nowait()
                    self._send_command(command)
                
                # Read responses/status
                self._read_responses()
                
                time.sleep(0.1)  # Small delay
                
            except Exception as e:
                logger.error(f"Communication error: {e}")
                time.sleep(1)
    
    def _send_command(self, command: str):
        """Send command to hardware"""
        try:
            if self.mode == "wifi":
                self._send_wifi_command(command)
            elif self.mode in ["serial", "wokwi"]:
                self._send_serial_command(command)
            elif self.mode == "mock":
                self._process_mock_command(command)
        except Exception as e:
            logger.error(f"Failed to send command {command}: {e}")
    
    def _send_wifi_command(self, command: str):
        """Send command via WiFi/HTTP"""
        if command.startswith("PWM:"):
            # Parse PWM command
            parts = command.split(":")
            if len(parts) == 3:
                pin = int(parts[1])
                duty = int(parts[2])
                
                requests.post(f"http://{self.wifi_ip}/api/control", 
                            data={'pin': pin, 'duty': duty}, timeout=2)
        elif command == "RESET":
            requests.post(f"http://{self.wifi_ip}/api/reset", timeout=2)
    
    def _send_serial_command(self, command: str):
        """Send command via serial"""
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.write((command + "\n").encode())
    
    def _process_mock_command(self, command: str):
        """Process command in mock mode"""
        if command.startswith("PWM:"):
            parts = command.split(":")
            if len(parts) == 3:
                pin = int(parts[1])
                duty = int(parts[2])
                
                # Find appliance by pin
                for name, info in self.appliances.items():
                    if info['pin'] == pin:
                        self.appliance_states[name] = duty
                        power = info['max_power'] * (duty / 255.0)
                        logger.info(f"Mock: {name} set to {duty}/255 ({power:.1f}W)")
                        break
        elif command == "RESET":
            self.appliance_states = {name: 0 for name in self.appliances.keys()}
            logger.info("Mock: All appliances reset")
    
    def _read_responses(self):
        """Read responses from hardware"""
        try:
            if self.mode == "wifi":
                self._read_wifi_status()
            elif self.mode in ["serial", "wokwi"]:
                self._read_serial_responses()
            elif self.mode == "mock":
                self._update_mock_status()
        except Exception as e:
            logger.error(f"Failed to read responses: {e}")
    
    def _read_wifi_status(self):
        """Read status via WiFi"""
        try:
            response = requests.get(f"http://{self.wifi_ip}/api/status", timeout=2)
            if response.status_code == 200:
                data = response.json()
                self._update_status_data(data)
        except requests.RequestException:
            pass
    
    def _read_serial_responses(self):
        """Read responses via serial"""
        if self.serial_port and self.serial_port.is_open:
            try:
                if self.serial_port.in_waiting > 0:
                    line = self.serial_port.readline().decode('utf-8', errors='ignore').strip()
                    
                    if line.startswith("JSON:"):
                        # Parse JSON status
                        json_str = line[5:]  # Remove "JSON:" prefix
                        try:
                            data = json.loads(json_str)
                            self._update_status_data(data)
                        except json.JSONDecodeError:
                            pass
                    elif line:
                        # Store other responses
                        self.response_queue.put(line)
            except Exception as e:
                logger.error(f"Serial read error: {e}")
    
    def _update_mock_status(self):
        """Update mock status data"""
        total_power = 0
        active_appliances = []
        
        for name, duty in self.appliance_states.items():
            if duty > 0:
                power = self.appliances[name]['max_power'] * (duty / 255.0)
                total_power += power
                active_appliances.append({
                    'name': name,
                    'pin': self.appliances[name]['pin'],
                    'duty': duty,
                    'power': power,
                    'powerPercent': (duty / 255.0) * 100,
                    'maxPower': self.appliances[name]['max_power'],
                    'isShiftable': self.appliances[name]['shiftable']
                })
        
        # Simulate sensor data
        import math
        t = time.time()
        self.sensor_data = {
            'temperature': 25.0 + math.sin(t / 100) * 3,
            'humidity': 50.0 + math.cos(t / 150) * 10,
            'voltage': 230.0 + math.sin(t / 80) * 5,
            'current': total_power / 230.0 if total_power > 0 else 0,
            'total_power': total_power
        }
        
        self.status_data = {
            'uptime': int(t),
            'totalPower': total_power,
            'systemActive': total_power > 0,
            'appliances': active_appliances,
            'sensors': self.sensor_data
        }
    
    def _update_status_data(self, data: dict):
        """Update internal status data"""
        self.status_data = data
        
        # Update appliance states
        if 'appliances' in data:
            for appliance in data['appliances']:
                name = appliance.get('name')
                if name in self.appliance_states:
                    self.appliance_states[name] = appliance.get('duty', 0)
        
        # Update sensor data
        if 'sensors' in data:
            self.sensor_data.update(data['sensors'])
    
    def set_appliance_power(self, appliance_name: str, power_percent: float) -> bool:
        """
        Set appliance power level
        
        Args:
            appliance_name: Name of appliance
            power_percent: Power level (0-100%)
        
        Returns:
            True if command sent successfully
        """
        if appliance_name not in self.appliances:
            logger.error(f"Unknown appliance: {appliance_name}")
            return False
        
        if not 0 <= power_percent <= 100:
            logger.error(f"Invalid power percent: {power_percent}")
            return False
        
        pin = self.appliances[appliance_name]['pin']
        duty = int((power_percent / 100.0) * 255)
        
        command = f"PWM:{pin}:{duty}"
        self.command_queue.put(command)
        
        logger.info(f"Setting {appliance_name} to {power_percent}% power")
        return True
    
    def get_appliance_status(self) -> Dict[str, Dict]:
        """Get current status of all appliances"""
        status = {}
        
        for name, info in self.appliances.items():
            duty = self.appliance_states.get(name, 0)
            power_percent = (duty / 255.0) * 100
            current_power = info['max_power'] * (duty / 255.0)
            
            status[name] = {
                'pin': info['pin'],
                'duty': duty,
                'power_percent': power_percent,
                'current_power': current_power,
                'max_power': info['max_power'],
                'is_shiftable': info['shiftable'],
                'is_active': duty > 0
            }
        
        return status
    
    def get_sensor_data(self) -> Dict[str, float]:
        """Get current sensor readings"""
        return self.sensor_data.copy()
    
    def get_system_status(self) -> Dict:
        """Get overall system status"""
        return self.status_data.copy()
    
    def reset_all_appliances(self) -> bool:
        """Reset all appliances to OFF state"""
        self.command_queue.put("RESET")
        logger.info("Resetting all appliances")
        return True
    
    def disconnect(self):
        """Disconnect from hardware"""
        self.running = False
        
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
        
        self.connected = False
        logger.info("Disconnected from hardware")

# Example usage and testing
if __name__ == "__main__":
    # Test hardware interface
    hw = HardwareInterface(mode="auto")
    
    if hw.connect():
        print("✓ Hardware connected successfully!")
        print(f"Connection mode: {hw.mode}")
        
        # Test appliance control
        print("\nTesting appliance control...")
        hw.set_appliance_power("FAN", 50)
        hw.set_appliance_power("LIGHT", 75)
        
        time.sleep(2)
        
        # Get status
        print("\nAppliance Status:")
        status = hw.get_appliance_status()
        for name, info in status.items():
            if info['is_active']:
                print(f"  {name}: {info['power_percent']:.1f}% ({info['current_power']:.1f}W)")
        
        print("\nSensor Data:")
        sensors = hw.get_sensor_data()
        for sensor, value in sensors.items():
            print(f"  {sensor}: {value}")
        
        # Reset and disconnect
        time.sleep(2)
        hw.reset_all_appliances()
        
        time.sleep(1)
        hw.disconnect()
    else:
        print("✗ Failed to connect to hardware")
        print("Available modes: wifi, serial, wokwi, mock")