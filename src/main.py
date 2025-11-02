"""
Python Host Controller for Smart Energy Scheduler
Communicates with Wokwi Arduino simulation via serial for real-time appliance control.
"""

import serial
import time
import json
import logging
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
import threading
from dataclasses import dataclass
import queue

from appliances import ApplianceManager, slot_to_time_string
from scheduler import SmartEnergyScheduler, SchedulingMode, SchedulingResult
from rule_based import create_sample_pricing_profile, create_sample_renewable_profile

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class SimulationConfig:
    """Configuration for simulation parameters."""
    serial_port: str = "COM3"  # Default port (adjust for your system)
    baud_rate: int = 9600
    time_acceleration: int = 900  # 15 min real-time = 1 sec simulation
    simulation_speed: float = 1.0  # Speed multiplier for demo
    auto_mode: bool = True
    log_events: bool = True

class SerialCommunicator:
    """Handles serial communication with Wokwi Arduino."""
    
    def __init__(self, config: SimulationConfig):
        self.config = config
        self.serial_connection = None
        self.is_connected = False
        self.message_queue = queue.Queue()
        self.response_queue = queue.Queue()
        
    def connect(self) -> bool:
        """Establish serial connection with Arduino."""
        try:
            # Try common ports for different platforms
            possible_ports = [
                self.config.serial_port,
                "/dev/ttyUSB0",  # Linux
                "/dev/ttyACM0",  # Linux Arduino
                "/dev/cu.usbmodem*",  # macOS
                "COM1", "COM2", "COM3", "COM4", "COM5"  # Windows
            ]
            
            for port in possible_ports:
                try:
                    if "*" in port:
                        continue  # Skip wildcard entries for now
                    
                    logger.info(f"Attempting to connect to {port}...")
                    self.serial_connection = serial.Serial(
                        port=port,
                        baudrate=self.config.baud_rate,
                        timeout=1
                    )
                    
                    # Wait for Arduino to initialize
                    time.sleep(2)
                    
                    # Test connection
                    self.send_command("STATUS")
                    response = self.read_response(timeout=3)
                    
                    if response and "APPLIANCE STATUS" in response:
                        self.is_connected = True
                        logger.info(f"Successfully connected to Arduino on {port}")
                        return True
                    else:
                        self.serial_connection.close()
                        
                except (serial.SerialException, OSError) as e:
                    if self.serial_connection:
                        self.serial_connection.close()
                    continue
            
            logger.error("Could not establish serial connection")
            return False
            
        except Exception as e:
            logger.error(f"Connection error: {str(e)}")
            return False
    
    def send_command(self, command: str) -> bool:
        """Send command to Arduino."""
        if not self.is_connected or not self.serial_connection:
            logger.warning("No serial connection available")
            return False
        
        try:
            command_with_newline = command + '\n'
            self.serial_connection.write(command_with_newline.encode())
            self.serial_connection.flush()
            
            if self.config.log_events:
                logger.debug(f"Sent command: {command}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send command '{command}': {str(e)}")
            return False
    
    def read_response(self, timeout: float = 1.0) -> Optional[str]:
        """Read response from Arduino."""
        if not self.is_connected or not self.serial_connection:
            return None
        
        try:
            self.serial_connection.timeout = timeout
            response_lines = []
            
            start_time = time.time()
            while time.time() - start_time < timeout:
                if self.serial_connection.in_waiting > 0:
                    line = self.serial_connection.readline().decode().strip()
                    if line:
                        response_lines.append(line)
                        if self.config.log_events:
                            logger.debug(f"Received: {line}")
                time.sleep(0.01)
            
            return '\n'.join(response_lines) if response_lines else None
            
        except Exception as e:
            logger.error(f"Failed to read response: {str(e)}")
            return None
    
    def set_appliance(self, pin: int, state: bool) -> bool:
        """Set appliance state via pin control."""
        command = f"PIN:{pin}:{1 if state else 0}"
        return self.send_command(command)
    
    def get_status(self) -> Optional[str]:
        """Get current appliance status."""
        if self.send_command("STATUS"):
            return self.read_response(timeout=2)
        return None
    
    def reset_all(self) -> bool:
        """Reset all appliances to OFF."""
        return self.send_command("RESET")
    
    def test_leds(self) -> bool:
        """Run LED test sequence."""
        return self.send_command("TEST")
    
    def disconnect(self):
        """Close serial connection."""
        if self.serial_connection:
            self.serial_connection.close()
            self.is_connected = False
            logger.info("Serial connection closed")

class SmartHomeSimulator:
    """Main simulation controller that orchestrates the entire system."""
    
    def __init__(self, config: SimulationConfig = None):
        if config is None:
            config = SimulationConfig()
        
        self.config = config
        self.communicator = SerialCommunicator(config)
        
        # Initialize core components
        self.appliance_manager = ApplianceManager()
        self.scheduler = SmartEnergyScheduler(self.appliance_manager)
        
        # Simulation state
        self.current_slot = 0  # Current 15-minute time slot (0-95)
        self.simulation_day = 0
        self.is_running = False
        self.current_schedule = {}
        self.current_pricing = []
        self.current_renewable = []
        
        # Metrics tracking
        self.daily_metrics = []
        self.total_cost = 0.0
        self.total_energy = 0.0
        
        # Event callbacks
        self.on_schedule_update: Optional[Callable] = None
        self.on_time_advance: Optional[Callable] = None
        self.on_metrics_update: Optional[Callable] = None
    
    def initialize(self) -> bool:
        """Initialize the simulation system."""
        logger.info("Initializing Smart Home Simulator...")
        
        # Connect to Arduino
        if not self.communicator.connect():
            logger.error("Failed to connect to Arduino. Check connection and port.")
            return False
        
        # Reset all appliances
        self.communicator.reset_all()
        time.sleep(0.5)
        
        # Run initial test
        logger.info("Running LED test...")
        self.communicator.test_leds()
        time.sleep(2)
        
        # Load ML model if available
        try:
            # Placeholder for ML model loading
            # self.scheduler.load_ml_model("../models/trained_model")
            pass
        except Exception as e:
            logger.warning(f"Could not load ML model: {str(e)}")
        
        logger.info("Simulation initialized successfully")
        return True
    
    def start_simulation(self, 
                        mode: SchedulingMode = SchedulingMode.ADAPTIVE,
                        num_days: int = 1):
        """Start the main simulation loop."""
        if not self.communicator.is_connected:
            logger.error("Not connected to Arduino")
            return
        
        self.is_running = True
        logger.info(f"Starting simulation for {num_days} day(s) in {mode.value} mode")
        
        try:
            for day in range(num_days):
                self.simulation_day = day
                logger.info(f"Starting day {day + 1}/{num_days}")
                
                # Generate daily profiles
                self.current_pricing = self._generate_daily_pricing()
                self.current_renewable = self._generate_daily_renewable()
                
                # Run daily scheduling
                self._run_daily_simulation(mode)
                
                if not self.is_running:  # Check for stop signal
                    break
                    
                # Brief pause between days
                time.sleep(1)
        
        except KeyboardInterrupt:
            logger.info("Simulation interrupted by user")
        except Exception as e:
            logger.error(f"Simulation error: {str(e)}")
        finally:
            self.stop_simulation()
    
    def _run_daily_simulation(self, mode: SchedulingMode):
        """Run simulation for a single day."""
        
        # Generate optimal schedule for the day
        scheduling_result = self.scheduler.schedule_appliances(
            self.current_pricing,
            self.current_renewable,
            mode
        )
        
        self.current_schedule = scheduling_result.schedule
        
        logger.info(f"Daily schedule generated: {len(self.current_schedule)} appliances")
        logger.info(f"Estimated cost: ${scheduling_result.metrics.total_cost:.2f}")
        
        # Execute schedule in real-time simulation
        for slot in range(96):  # 96 time slots per day
            self.current_slot = slot
            
            if not self.is_running:
                break
            
            self._execute_time_slot(slot)
            
            # Advance time (accelerated)
            sleep_time = (15 * 60) / self.config.time_acceleration  # Real 15min -> sim time
            sleep_time *= self.config.simulation_speed
            time.sleep(sleep_time)
        
        # Record daily metrics
        self.daily_metrics.append(scheduling_result.metrics)
        
        # End of day summary
        self._log_daily_summary(scheduling_result)
    
    def _execute_time_slot(self, slot: int):
        """Execute appliance control for current time slot."""
        
        time_str = slot_to_time_string(slot)
        active_appliances = []
        
        # Check which appliances should be running
        for app_name, scheduled_slots in self.current_schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            
            if appliance and slot in scheduled_slots:
                # Turn on appliance
                success = self.communicator.set_appliance(appliance.pin_number, True)
                if success:
                    active_appliances.append(app_name)
            elif appliance:
                # Turn off appliance
                self.communicator.set_appliance(appliance.pin_number, False)
        
        # Log current state
        if self.config.log_events and active_appliances:
            logger.info(f"Time {time_str}: Active appliances: {', '.join(active_appliances)}")
        
        # Calculate current metrics
        self._update_real_time_metrics(slot, active_appliances)
        
        # Trigger callbacks
        if self.on_time_advance:
            self.on_time_advance(slot, time_str, active_appliances)
    
    def _update_real_time_metrics(self, slot: int, active_appliances: List[str]):
        """Update real-time metrics for monitoring."""
        
        current_load = 0.0
        current_cost = 0.0
        
        for app_name in active_appliances:
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                current_load += appliance.power_consumption
                energy_kwh = (appliance.power_consumption * 0.25) / 1000
                current_cost += energy_kwh * self.current_pricing[slot]
        
        self.total_cost += current_cost
        self.total_energy += current_load * 0.25 / 1000  # kWh
        
        # Trigger metrics callback
        if self.on_metrics_update:
            metrics = {
                'slot': slot,
                'time': slot_to_time_string(slot),
                'current_load': current_load,
                'current_cost': current_cost,
                'cumulative_cost': self.total_cost,
                'cumulative_energy': self.total_energy,
                'active_appliances': len(active_appliances),
                'pricing': self.current_pricing[slot],
                'renewable': self.current_renewable[slot]
            }
            self.on_metrics_update(metrics)
    
    def _generate_daily_pricing(self) -> List[float]:
        """Generate pricing profile for the day."""
        # Use base profile with some daily variation
        base_pricing = create_sample_pricing_profile()
        
        # Add random daily variation (±20%)
        import random
        daily_multiplier = random.uniform(0.8, 1.2)
        
        return [price * daily_multiplier for price in base_pricing]
    
    def _generate_daily_renewable(self) -> List[float]:
        """Generate renewable generation profile for the day."""
        # Use base profile with weather variation
        base_renewable = create_sample_renewable_profile()
        
        # Simulate weather conditions
        import random
        weather_factor = random.choice([0.3, 0.7, 1.0, 1.2])  # cloudy to sunny
        
        return [gen * weather_factor for gen in base_renewable]
    
    def _log_daily_summary(self, result: SchedulingResult):
        """Log summary of daily performance."""
        logger.info("=" * 50)
        logger.info(f"DAY {self.simulation_day + 1} SUMMARY")
        logger.info("=" * 50)
        logger.info(f"Mode used: {result.mode_used.value}")
        logger.info(f"Total cost: ${result.metrics.total_cost:.2f}")
        logger.info(f"Peak load: {result.metrics.peak_load:.0f}W")
        logger.info(f"PAR: {result.metrics.peak_to_average_ratio:.2f}")
        logger.info(f"Cost savings: {result.metrics.cost_savings_percent:.1f}%")
        logger.info(f"Success rate: {result.metrics.success_rate:.1%}")
        logger.info(f"Computation time: {result.metrics.computation_time:.3f}s")
        
        if result.failed_appliances:
            logger.warning(f"Failed to schedule: {', '.join(result.failed_appliances)}")
        
        logger.info("=" * 50)
    
    def manual_control(self):
        """Enter manual control mode for testing."""
        logger.info("Entering manual control mode. Type 'help' for commands.")
        
        while True:
            try:
                command = input("Manual> ").strip()
                
                if command.lower() in ['exit', 'quit']:
                    break
                elif command.lower() == 'help':
                    self._print_manual_help()
                elif command.lower() == 'status':
                    response = self.communicator.get_status()
                    if response:
                        print(response)
                elif command.lower() == 'reset':
                    self.communicator.reset_all()
                elif command.lower() == 'test':
                    self.communicator.test_leds()
                elif command.startswith('set '):
                    self._handle_manual_set(command)
                elif command.lower() == 'schedule':
                    self._run_manual_schedule()
                else:
                    # Try sending as direct command
                    self.communicator.send_command(command)
                    time.sleep(0.5)
                    response = self.communicator.read_response()
                    if response:
                        print(response)
                        
            except KeyboardInterrupt:
                break
        
        logger.info("Exiting manual control mode")
    
    def _print_manual_help(self):
        """Print manual control help."""
        help_text = """
Manual Control Commands:
  status          - Show appliance status
  reset           - Turn off all appliances
  test            - Run LED test sequence
  set <name> <on/off> - Control specific appliance
  schedule        - Run scheduling algorithm
  help            - Show this help
  exit/quit       - Exit manual mode
  
Appliance names: fridge, tv, washing, fan, mobile, light
Example: set fridge on
        """
        print(help_text)
    
    def _handle_manual_set(self, command: str):
        """Handle manual set command."""
        parts = command.split()
        if len(parts) != 3:
            print("Usage: set <appliance> <on/off>")
            return
        
        appliance_name = parts[1].upper()
        state_str = parts[2].lower()
        
        # Map common names to internal names
        name_mapping = {
            'FRIDGE': 'FRIDGE',
            'TV': 'TV',
            'WASHING': 'WASHING_MACHINE',
            'FAN': 'FAN',
            'MOBILE': 'MOBILE_CHARGER',
            'LIGHT': 'LIGHT'
        }
        
        if appliance_name in name_mapping:
            full_name = name_mapping[appliance_name]
            appliance = self.appliance_manager.get_appliance_by_name(full_name)
            
            if appliance:
                state = state_str in ['on', '1', 'true']
                success = self.communicator.set_appliance(appliance.pin_number, state)
                if success:
                    print(f"{full_name} turned {'ON' if state else 'OFF'}")
                else:
                    print(f"Failed to control {full_name}")
            else:
                print(f"Appliance {appliance_name} not found")
        else:
            print(f"Unknown appliance: {appliance_name}")
            print("Available: fridge, tv, washing, fan, mobile, light")
    
    def _run_manual_schedule(self):
        """Run scheduling algorithm manually."""
        print("Running scheduling algorithm...")
        
        # Use current or sample profiles
        pricing = self.current_pricing if self.current_pricing else create_sample_pricing_profile()
        renewable = self.current_renewable if self.current_renewable else create_sample_renewable_profile()
        
        # Run scheduler
        result = self.scheduler.schedule_appliances(pricing, renewable, SchedulingMode.ADAPTIVE)
        
        print(f"Schedule generated for {len(result.schedule)} appliances:")
        for app_name, slots in result.schedule.items():
            if slots:
                start_time = slot_to_time_string(slots[0])
                end_time = slot_to_time_string(slots[-1])
                print(f"  {app_name}: {start_time} - {end_time}")
        
        # Ask if user wants to apply schedule
        apply = input("Apply this schedule? (y/n): ").lower()
        if apply in ['y', 'yes']:
            self.current_schedule = result.schedule
            current_slot = 0  # Assume starting from midnight
            self._execute_time_slot(current_slot)
            print("Schedule applied!")
    
    def stop_simulation(self):
        """Stop the simulation."""
        self.is_running = False
        self.communicator.reset_all()
        logger.info("Simulation stopped")
    
    def cleanup(self):
        """Clean up resources."""
        self.stop_simulation()
        self.communicator.disconnect()
        logger.info("Cleanup completed")

# Sample usage and testing
if __name__ == "__main__":
    # Create simulation configuration
    config = SimulationConfig(
        serial_port="COM3",  # Adjust for your system
        time_acceleration=900,  # 15 min = 1 sec
        simulation_speed=1.0,
        auto_mode=True,
        log_events=True
    )
    
    # Create and initialize simulator
    simulator = SmartHomeSimulator(config)
    
    print("Smart Home Energy Scheduler - Wokwi Integration")
    print("=" * 60)
    
    if not simulator.initialize():
        print("Failed to initialize simulator. Check Wokwi connection.")
        exit(1)
    
    # Setup event callbacks for monitoring
    def on_time_advance(slot, time_str, active_appliances):
        if active_appliances:
            print(f"[{time_str}] Active: {', '.join(active_appliances)}")
    
    def on_metrics_update(metrics):
        if metrics['slot'] % 4 == 0:  # Log every hour
            print(f"[{metrics['time']}] Load: {metrics['current_load']:.0f}W, "
                  f"Cost: ${metrics['cumulative_cost']:.2f}")
    
    simulator.on_time_advance = on_time_advance
    simulator.on_metrics_update = on_metrics_update
    
    try:
        # Choose mode
        print("\nSelect mode:")
        print("1. Auto simulation (1 day)")
        print("2. Manual control")
        print("3. Quick demo (accelerated)")
        
        choice = input("Enter choice (1-3): ").strip()
        
        if choice == "1":
            simulator.start_simulation(SchedulingMode.ADAPTIVE, num_days=1)
        elif choice == "2":
            simulator.manual_control()
        elif choice == "3":
            # Quick demo with high acceleration
            config.time_acceleration = 96  # 15min = 9.375 sec
            config.simulation_speed = 10.0  # 10x faster
            simulator.config = config
            simulator.start_simulation(SchedulingMode.HYBRID_RULE_MKP, num_days=1)
        else:
            print("Invalid choice")
    
    except KeyboardInterrupt:
        print("\nSimulation interrupted")
    finally:
        simulator.cleanup()
        print("Simulation ended")