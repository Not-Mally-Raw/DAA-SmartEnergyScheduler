#!/usr/bin/env python3
"""
🎯 LIVE HARDWARE CIRCUIT DEMONSTRATION

This script demonstrates the SmartEnergyScheduler hardware integration
with visual LED circuits, real-time monitoring, and interactive control.

Features:
- Live ESP32 circuit simulation  
- Visual LED indicators for appliances
- Real-time power monitoring
- Interactive hardware controls
- Wokwi integration demo

Run this script while the dashboard is open to see circuits in action!
"""

import sys
import time
import threading
from pathlib import Path

# Add src directory to path
sys.path.append(str(Path(__file__).parent / 'src'))

try:
    from hardware_interface import HardwareInterface
    print("✓ Hardware interface loaded")
except ImportError as e:
    print(f"✗ Hardware interface not available: {e}")
    sys.exit(1)

def animated_banner():
    """Display animated banner."""
    banner = """
    ╔══════════════════════════════════════════════════════════════╗
    ║                                                              ║
    ║           🚀 SMART ENERGY SCHEDULER LIVE DEMO 🚀             ║
    ║                                                              ║
    ║              Hardware Circuits in Action!                   ║
    ║                                                              ║
    ╚══════════════════════════════════════════════════════════════╝
    """
    print(banner)

def demo_appliance_sequence(hw):
    """Demonstrate appliance control sequence."""
    print("\n🎬 STARTING APPLIANCE DEMONSTRATION")
    print("=" * 50)
    
    # Demo sequence: Turn on appliances one by one
    appliance_demo = [
        ("💡 LIGHT", "LIGHT", 100, "🔴 Red LED ON"),
        ("🌀 FAN", "FAN", 75, "🟣 Purple LED ON"), 
        ("📺 TV", "TV", 100, "🟢 Green LED ON"),
        ("❄️ FRIDGE", "FRIDGE", 50, "🔵 Blue LED ON"),
        ("🔋 MOBILE_CHARGER", "MOBILE_CHARGER", 25, "🟠 Orange LED ON"),
        ("🧺 WASHING_MACHINE", "WASHING_MACHINE", 80, "🟡 Yellow LED ON")
    ]
    
    print("\n🎭 Act 1: Powering Up Home Appliances")
    for desc, appliance, power, visual in appliance_demo:
        print(f"\n⚡ Activating {desc} at {power}%...")
        hw.set_appliance_power(appliance, power)
        print(f"   {visual} - {power}% power")
        time.sleep(2)
        
        # Show status
        status = hw.get_appliance_status()
        if appliance in status:
            current_power = status[appliance]['current_power']
            print(f"   📊 Consuming: {current_power:.1f}W")
    
    # Show total consumption
    total_power = sum(info['current_power'] for info in hw.get_appliance_status().values())
    print(f"\n🏠 Total Home Consumption: {total_power:.1f}W")
    
    time.sleep(3)
    
    print("\n🎭 Act 2: Smart Energy Optimization")
    
    # Optimization sequence
    optimization_steps = [
        ("Reduce WASHING_MACHINE to 40%", "WASHING_MACHINE", 40),
        ("Dim LIGHT to 60%", "LIGHT", 60),
        ("Set FAN to 50%", "FAN", 50),
        ("Reduce FRIDGE to 30%", "FRIDGE", 30)
    ]
    
    for step, appliance, power in optimization_steps:
        print(f"\n🔧 {step}...")
        hw.set_appliance_power(appliance, power)
        time.sleep(1.5)
        
        # Show new total
        total_power = sum(info['current_power'] for info in hw.get_appliance_status().values())
        print(f"   📉 New total: {total_power:.1f}W")
    
    print("\n🎭 Act 3: Emergency Scenario")
    time.sleep(2)
    
    print("\n🚨 EMERGENCY: High power demand detected!")
    print("🛑 Activating emergency power reduction...")
    
    # Emergency shutdown sequence
    emergency_sequence = [
        ("WASHING_MACHINE", 0, "🟡 Yellow LED OFF"),
        ("TV", 0, "🟢 Green LED OFF"), 
        ("FAN", 25, "🟣 Purple LED DIM"),
        ("LIGHT", 30, "🔴 Red LED DIM")
    ]
    
    for appliance, power, visual in emergency_sequence:
        hw.set_appliance_power(appliance, power)
        print(f"   {visual}")
        time.sleep(1)
    
    final_power = sum(info['current_power'] for info in hw.get_appliance_status().values())
    print(f"\n✅ Crisis averted! Power reduced to {final_power:.1f}W")
    
    time.sleep(3)
    
    print("\n🎭 Finale: System Reset")
    hw.reset_all_appliances()
    print("🔌 All LEDs OFF - System ready for next cycle")

def sensor_monitoring_demo(hw):
    """Demonstrate sensor monitoring."""
    print("\n📊 ENVIRONMENTAL MONITORING DEMO")
    print("=" * 40)
    
    for i in range(5):
        sensors = hw.get_sensor_data()
        print(f"\n📈 Reading {i+1}/5:")
        print(f"   🌡️  Temperature: {sensors.get('temperature', 0):.1f}°C")
        print(f"   💧 Humidity: {sensors.get('humidity', 0):.1f}%")  
        print(f"   ⚡ Voltage: {sensors.get('voltage', 0):.1f}V")
        print(f"   🔌 Current: {sensors.get('current', 0):.2f}A")
        time.sleep(2)

def interactive_control_demo(hw):
    """Interactive control demonstration."""
    print("\n🎮 INTERACTIVE CONTROL DEMO")
    print("=" * 35)
    print("Watch the dashboard 'Hardware Circuits' tab while running this!")
    print()
    
    control_sequences = [
        # Living room scene
        ("🏠 Living Room Evening Scene", [
            ("LIGHT", 80, "💡 Main lights on"),
            ("TV", 100, "📺 TV on for movie"),
            ("FAN", 60, "🌀 Fan for comfort")
        ]),
        
        # Kitchen scene  
        ("🍳 Kitchen Cooking Scene", [
            ("LIGHT", 100, "💡 Bright kitchen lights"),
            ("WASHING_MACHINE", 90, "🧺 Dishwashing cycle"),
            ("MOBILE_CHARGER", 100, "🔋 Charging devices")
        ]),
        
        # Night mode
        ("🌙 Night Mode Scene", [
            ("LIGHT", 20, "💡 Dim night lighting"),
            ("FRIDGE", 40, "❄️ Quiet fridge mode"), 
            ("MOBILE_CHARGER", 50, "🔋 Slow charging")
        ])
    ]
    
    for scene_name, controls in control_sequences:
        print(f"\n🎬 Setting up: {scene_name}")
        
        # Reset first
        hw.reset_all_appliances()
        time.sleep(1)
        
        # Apply scene
        for appliance, power, description in controls:
            print(f"   {description}")
            hw.set_appliance_power(appliance, power)
            time.sleep(1)
        
        # Show scene power consumption
        total_power = sum(info['current_power'] for info in hw.get_appliance_status().values())
        print(f"   ⚡ Scene total: {total_power:.1f}W")
        
        print("   ⏱️  Scene active for 5 seconds...")
        time.sleep(5)

def wokwi_integration_demo():
    """Show Wokwi integration instructions."""
    print("\n🎯 WOKWI VISUAL SIMULATION")
    print("=" * 35)
    print("""
🚀 TO SEE ACTUAL LED CIRCUITS IN ACTION:

1. Open new browser tab: https://wokwi.com
2. Create new ESP32 project
3. Copy code from: WOKWI_SETUP_GUIDE.md
4. Add LED components (Red, Blue, Green, Yellow, Purple, Orange)
5. Wire LEDs to GPIO pins: 2, 4, 5, 18, 19, 21
6. Add LCD display and DHT22 sensor
7. Click ▶️ RUN SIMULATION

🎉 YOU'LL SEE:
- 6 LEDs lighting up when appliances turn on
- LCD showing real-time power consumption  
- Temperature/humidity readings
- Interactive web interface
- Serial monitor with JSON data

This is the REAL visual hardware simulation!
    """)

def main():
    """Main demonstration."""
    animated_banner()
    
    print("🔧 Initializing hardware interface...")
    hw = HardwareInterface(mode="auto")
    
    if not hw.connect():
        print("❌ Hardware connection failed!")
        print("💡 Running in demonstration mode...")
        return
    
    print(f"✅ Hardware connected via {hw.mode.upper()}")
    print("\n🎪 STARTING LIVE DEMONSTRATION")
    print("🖥️  Open http://localhost:8502 → 'Hardware Circuits' tab to watch!")
    
    input("\n⏯️  Press ENTER to start the demo...")
    
    try:
        # Run demonstration sequences
        demo_appliance_sequence(hw)
        
        print("\n" + "="*60)
        sensor_monitoring_demo(hw)
        
        print("\n" + "="*60)  
        interactive_control_demo(hw)
        
        print("\n" + "="*60)
        wokwi_integration_demo()
        
        print("\n🎉 DEMONSTRATION COMPLETE!")
        print("✨ Your SmartEnergyScheduler hardware integration is working perfectly!")
        
    except KeyboardInterrupt:
        print("\n⏹️  Demo interrupted by user")
    
    finally:
        # Clean shutdown
        print("\n🧹 Cleaning up...")
        hw.reset_all_appliances()
        hw.disconnect()
        print("✅ Demo complete - all systems reset")

if __name__ == "__main__":
    main()