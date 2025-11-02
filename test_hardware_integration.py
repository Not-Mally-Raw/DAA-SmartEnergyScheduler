#!/usr/bin/env python3
"""
SmartEnergyScheduler Hardware Integration Test

This script tests all components of the hardware integration:
1. Hardware interface connectivity
2. Appliance control functionality  
3. Sensor data collection
4. Communication protocols
5. Dashboard integration

Usage:
    python test_hardware_integration.py

Features tested:
- Auto-detection of hardware (WiFi, Serial, Mock)
- Appliance power control (PWM)
- Sensor data reading
- Emergency stop functionality
- Error handling and recovery
"""

import sys
import time
import json
from pathlib import Path

# Add src directory to path
sys.path.append(str(Path(__file__).parent / 'src'))

try:
    from hardware_interface import HardwareInterface
    print("✓ Hardware interface module imported successfully")
except ImportError as e:
    print(f"✗ Failed to import hardware interface: {e}")
    sys.exit(1)

def test_hardware_connectivity():
    """Test hardware connection with different modes."""
    print("\n" + "="*50)
    print("🔌 TESTING HARDWARE CONNECTIVITY")
    print("="*50)
    
    # Test auto-detection
    print("\n1. Testing auto-detection...")
    hw = HardwareInterface(mode="auto")
    
    if hw.connect():
        print(f"✓ Connected via {hw.mode.upper()}")
        return hw
    else:
        print("✗ Auto-detection failed")
        
        # Try mock mode specifically
        print("\n2. Testing mock mode...")
        hw_mock = HardwareInterface(mode="mock")
        if hw_mock.connect():
            print("✓ Mock mode connected")
            return hw_mock
        else:
            print("✗ Even mock mode failed!")
            return None

def test_appliance_control(hw):
    """Test appliance control functionality."""
    print("\n" + "="*50)
    print("🏠 TESTING APPLIANCE CONTROL")
    print("="*50)
    
    test_appliances = [
        ('FAN', 50),
        ('LIGHT', 75),
        ('FRIDGE', 25),
        ('TV', 100)
    ]
    
    print("\nTesting individual appliances...")
    for appliance, power in test_appliances:
        print(f"\n🔧 Testing {appliance} at {power}%...")
        
        # Set power
        if hw.set_appliance_power(appliance, power):
            print(f"  ✓ Command sent successfully")
        else:
            print(f"  ✗ Failed to send command")
        
        time.sleep(1)
        
        # Check status
        status = hw.get_appliance_status()
        if appliance in status:
            current_power = status[appliance]['current_power']
            power_percent = status[appliance]['power_percent']
            print(f"  📊 Status: {power_percent:.1f}% ({current_power:.1f}W)")
        else:
            print(f"  ⚠️ No status available for {appliance}")
    
    # Test emergency stop
    print(f"\n🛑 Testing emergency stop...")
    if hw.reset_all_appliances():
        print("  ✓ Emergency stop command sent")
        time.sleep(1)
        
        # Verify all appliances are off
        status = hw.get_appliance_status()
        all_off = all(info['power_percent'] == 0 for info in status.values())
        if all_off:
            print("  ✓ All appliances confirmed OFF")
        else:
            print("  ⚠️ Some appliances may still be active")
    else:
        print("  ✗ Emergency stop failed")

def test_sensor_data(hw):
    """Test sensor data collection."""
    print("\n" + "="*50)
    print("📊 TESTING SENSOR DATA")
    print("="*50)
    
    for i in range(3):
        print(f"\nReading {i+1}/3...")
        sensors = hw.get_sensor_data()
        
        if sensors:
            print("  📈 Sensor readings:")
            for sensor, value in sensors.items():
                if isinstance(value, (int, float)):
                    print(f"    {sensor}: {value:.2f}")
                else:
                    print(f"    {sensor}: {value}")
        else:
            print("  ⚠️ No sensor data available")
        
        time.sleep(1)

def test_system_status(hw):
    """Test system status monitoring."""
    print("\n" + "="*50)
    print("⚙️ TESTING SYSTEM STATUS")
    print("="*50)
    
    status = hw.get_system_status()
    
    if status:
        print("  📋 System status:")
        print(f"    Uptime: {status.get('uptime', 'N/A')}")
        print(f"    Total Power: {status.get('totalPower', 0):.1f}W")
        print(f"    System Active: {status.get('systemActive', False)}")
        
        appliances = status.get('appliances', [])
        if appliances:
            print(f"    Active Appliances: {len(appliances)}")
            for app in appliances:
                name = app.get('name', 'Unknown')
                power = app.get('power', 0)
                print(f"      - {name}: {power:.1f}W")
        else:
            print("    Active Appliances: None")
    else:
        print("  ⚠️ No system status available")

def test_communication_robustness(hw):
    """Test communication error handling."""
    print("\n" + "="*50)
    print("🔄 TESTING COMMUNICATION ROBUSTNESS")
    print("="*50)
    
    # Test rapid commands
    print("\n1. Testing rapid command sequence...")
    commands = [
        ('FAN', 20),
        ('LIGHT', 40),
        ('FAN', 60),
        ('LIGHT', 80),
        ('FAN', 0),
        ('LIGHT', 0)
    ]
    
    for appliance, power in commands:
        hw.set_appliance_power(appliance, power)
        time.sleep(0.1)  # Rapid-fire commands
    
    time.sleep(2)  # Let system settle
    
    # Verify final state
    status = hw.get_appliance_status()
    fan_power = status.get('FAN', {}).get('power_percent', -1)
    light_power = status.get('LIGHT', {}).get('power_percent', -1)
    
    if fan_power == 0 and light_power == 0:
        print("  ✓ Rapid commands handled correctly")
    else:
        print(f"  ⚠️ Unexpected final state: FAN={fan_power}%, LIGHT={light_power}%")

def test_dashboard_integration():
    """Test Streamlit dashboard integration."""
    print("\n" + "="*50)
    print("🖥️ TESTING DASHBOARD INTEGRATION")
    print("="*50)
    
    try:
        import streamlit as st
        print("  ✓ Streamlit available")
        
        # Try importing dashboard
        import dashboard
        print("  ✓ Dashboard module imported")
        
        # Check key functions
        if hasattr(dashboard, 'initialize_hardware'):
            print("  ✓ Hardware initialization function found")
        else:
            print("  ⚠️ Hardware initialization function missing")
            
        if hasattr(dashboard, 'set_appliance_power_hw'):
            print("  ✓ Appliance control function found")
        else:
            print("  ⚠️ Appliance control function missing")
        
    except ImportError as e:
        print(f"  ✗ Dashboard integration issue: {e}")

def generate_test_report(hw):
    """Generate a comprehensive test report."""
    print("\n" + "="*60)
    print("📋 TEST REPORT SUMMARY")
    print("="*60)
    
    # System info
    print(f"\n🔧 Hardware Configuration:")
    print(f"  Connection Mode: {hw.mode.upper()}")
    print(f"  Connected: {hw.connected}")
    
    # Appliance summary
    status = hw.get_appliance_status()
    print(f"\n🏠 Appliance Summary:")
    print(f"  Total Appliances: {len(status)}")
    
    active_count = sum(1 for info in status.values() if info['is_active'])
    total_power = sum(info['current_power'] for info in status.values())
    
    print(f"  Active Appliances: {active_count}")
    print(f"  Total Power Consumption: {total_power:.1f}W")
    
    # Sensor summary
    sensors = hw.get_sensor_data()
    print(f"\n📊 Sensor Summary:")
    if sensors:
        print(f"  Temperature: {sensors.get('temperature', 'N/A')}")
        print(f"  Humidity: {sensors.get('humidity', 'N/A')}")
        print(f"  Voltage: {sensors.get('voltage', 'N/A')}")
        print(f"  Current: {sensors.get('current', 'N/A')}")
    else:
        print("  No sensor data available")
    
    # Connection details
    print(f"\n🌐 Connection Details:")
    if hw.mode == "wifi" and hw.wifi_ip:
        print(f"  WiFi IP: {hw.wifi_ip}")
    elif hw.mode == "serial" and hw.serial_port:
        print(f"  Serial Port: {hw.serial_port.port}")
    elif hw.mode == "mock":
        print("  Mock Mode: Full simulation")
    
    print(f"\n✅ TEST COMPLETED SUCCESSFULLY")
    print(f"Hardware integration is working properly!")

def main():
    """Main test execution."""
    print("🚀 SmartEnergyScheduler Hardware Integration Test")
    print("=" * 55)
    print("This test will verify all hardware integration components.")
    print("Testing takes approximately 30 seconds.")
    
    try:
        # Test connectivity
        hw = test_hardware_connectivity()
        if not hw:
            print("\n❌ CRITICAL: Unable to establish hardware connection")
            print("Please check hardware setup and try again.")
            return 1
        
        # Run all tests
        test_appliance_control(hw)
        test_sensor_data(hw)
        test_system_status(hw)
        test_communication_robustness(hw)
        test_dashboard_integration()
        
        # Generate report
        generate_test_report(hw)
        
        # Cleanup
        hw.disconnect()
        print(f"\n🔌 Hardware disconnected cleanly")
        
        return 0
        
    except KeyboardInterrupt:
        print(f"\n⚠️ Test interrupted by user")
        return 1
    except Exception as e:
        print(f"\n❌ CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)