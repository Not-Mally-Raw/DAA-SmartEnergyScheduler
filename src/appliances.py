"""
Appliance Models for Smart Energy Scheduler
Defines appliance characteristics, constraints, and behavior patterns.
"""

from dataclasses import dataclass
from typing import List, Tuple, Optional
from enum import Enum
import numpy as np

class ApplianceType(Enum):
    NON_SHIFTABLE = "non_shiftable"
    SHIFTABLE = "shiftable"
    CRITICAL = "critical"

@dataclass
class Appliance:
    """
    Represents a smart home appliance with energy and scheduling characteristics.
    """
    name: str
    power_consumption: float  # Watts
    duration: int  # Number of 15-minute slots
    priority: int  # 1-10 scale (10 = highest priority)
    appliance_type: ApplianceType
    pin_number: int  # Arduino pin for LED control
    
    # Time constraints
    earliest_start: int = 0  # Earliest slot (0-95, 0 = midnight)
    latest_end: int = 95  # Latest slot (0-95, 95 = 11:45 PM)
    
    # Operational constraints
    max_daily_runtime: Optional[int] = None  # Max slots per day
    min_break_between_runs: int = 0  # Minimum slots between operations
    
    # Comfort parameters
    user_preferred_slots: Optional[List[int]] = None
    comfort_penalty: float = 0.0  # Cost penalty for non-preferred slots
    
    def __post_init__(self):
        """Validate appliance parameters."""
        if not 0 <= self.priority <= 10:
            raise ValueError(f"Priority must be 0-10, got {self.priority}")
        if not 0 <= self.earliest_start <= 95:
            raise ValueError(f"Earliest start must be 0-95, got {self.earliest_start}")
        if not 0 <= self.latest_end <= 95:
            raise ValueError(f"Latest end must be 0-95, got {self.latest_end}")
        if self.latest_end < self.earliest_start + self.duration - 1:
            raise ValueError("Latest end must allow for full duration after earliest start")
    
    def get_feasible_slots(self) -> List[int]:
        """Get all time slots where this appliance can start running."""
        max_start = self.latest_end - self.duration + 1
        return list(range(self.earliest_start, min(max_start + 1, 96)))
    
    def get_energy_consumption(self) -> float:
        """Get total energy consumption in kWh."""
        return (self.power_consumption * self.duration * 0.25) / 1000  # 15min slots to hours
    
    def is_shiftable(self) -> bool:
        """Check if appliance scheduling can be optimized."""
        return self.appliance_type == ApplianceType.SHIFTABLE

class ApplianceManager:
    """Manages the collection of smart home appliances."""
    
    def __init__(self):
        self.appliances = self._create_default_appliances()
    
    def _create_default_appliances(self) -> List[Appliance]:
        """Create the standard set of smart home appliances."""
        return [
            # Non-shiftable appliances (always run during operation hours)
            Appliance(
                name="FRIDGE",
                power_consumption=150.0,
                duration=96,  # Runs all day
                priority=10,
                appliance_type=ApplianceType.NON_SHIFTABLE,
                pin_number=2,
                earliest_start=0,
                latest_end=95
            ),
            
            Appliance(
                name="TV",
                power_consumption=200.0,
                duration=16,  # 4 hours evening
                priority=8,
                appliance_type=ApplianceType.NON_SHIFTABLE,
                pin_number=3,
                earliest_start=72,  # 6 PM
                latest_end=91,  # 10:45 PM
                user_preferred_slots=list(range(72, 88))  # 6-10 PM
            ),
            
            # Shiftable appliances (can be optimally scheduled)
            Appliance(
                name="WASHING_MACHINE",
                power_consumption=2000.0,
                duration=8,  # 2 hours
                priority=7,
                appliance_type=ApplianceType.SHIFTABLE,
                pin_number=4,
                earliest_start=24,  # 6 AM
                latest_end=87,  # 9:45 PM
                max_daily_runtime=8,
                min_break_between_runs=16,  # 4 hours between cycles
                user_preferred_slots=list(range(36, 60)) + list(range(80, 88))  # 9AM-3PM, 8-10PM
            ),
            
            Appliance(
                name="FAN",
                power_consumption=75.0,
                duration=20,  # 5 hours
                priority=6,
                appliance_type=ApplianceType.SHIFTABLE,
                pin_number=5,
                earliest_start=32,  # 8 AM
                latest_end=91,  # 10:45 PM
                user_preferred_slots=list(range(32, 52)) + list(range(72, 92))  # 8AM-1PM, 6-11PM
            ),
            
            Appliance(
                name="MOBILE_CHARGER",
                power_consumption=20.0,
                duration=12,  # 3 hours
                priority=5,
                appliance_type=ApplianceType.SHIFTABLE,
                pin_number=6,
                earliest_start=0,
                latest_end=95,
                user_preferred_slots=list(range(0, 32)) + list(range(88, 96))  # Night + late evening
            ),
            
            Appliance(
                name="LIGHT",
                power_consumption=60.0,
                duration=12,  # 3 hours
                priority=4,
                appliance_type=ApplianceType.SHIFTABLE,
                pin_number=7,
                earliest_start=68,  # 5 PM
                latest_end=95,  # 11:45 PM
                user_preferred_slots=list(range(68, 96))  # 5 PM onwards
            )
        ]
    
    def get_appliance_by_name(self, name: str) -> Optional[Appliance]:
        """Get appliance by name."""
        for appliance in self.appliances:
            if appliance.name == name:
                return appliance
        return None
    
    def get_appliance_by_pin(self, pin: int) -> Optional[Appliance]:
        """Get appliance by Arduino pin number."""
        for appliance in self.appliances:
            if appliance.pin_number == pin:
                return appliance
        return None
    
    def get_shiftable_appliances(self) -> List[Appliance]:
        """Get all shiftable appliances for optimization."""
        return [app for app in self.appliances if app.is_shiftable()]
    
    def get_non_shiftable_appliances(self) -> List[Appliance]:
        """Get all non-shiftable appliances."""
        return [app for app in self.appliances if not app.is_shiftable()]
    
    def get_total_peak_load(self) -> float:
        """Calculate maximum possible simultaneous load."""
        return sum(app.power_consumption for app in self.appliances)
    
    def get_pin_mapping(self) -> dict:
        """Get mapping from appliance names to pin numbers."""
        return {app.name: app.pin_number for app in self.appliances}

# Utility functions for time slot management
def slot_to_time_string(slot: int) -> str:
    """Convert time slot (0-95) to readable time string."""
    if not 0 <= slot <= 95:
        raise ValueError(f"Slot must be 0-95, got {slot}")
    
    hour = slot // 4
    minute = (slot % 4) * 15
    return f"{hour:02d}:{minute:02d}"

def time_string_to_slot(time_str: str) -> int:
    """Convert time string (HH:MM) to slot number (0-95)."""
    try:
        hour, minute = map(int, time_str.split(':'))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError("Invalid time")
        slot = hour * 4 + minute // 15
        return min(slot, 95)  # Cap at 95 for 23:45
    except:
        raise ValueError(f"Invalid time format: {time_str}")

def get_time_slots_in_range(start_time: str, end_time: str) -> List[int]:
    """Get all time slots between start and end time (inclusive)."""
    start_slot = time_string_to_slot(start_time)
    end_slot = time_string_to_slot(end_time)
    return list(range(start_slot, end_slot + 1))

# Sample usage and testing
if __name__ == "__main__":
    # Create appliance manager
    manager = ApplianceManager()
    
    # Print all appliances
    print("Smart Home Appliances:")
    print("=" * 50)
    for app in manager.appliances:
        print(f"Name: {app.name}")
        print(f"  Power: {app.power_consumption}W")
        print(f"  Duration: {app.duration} slots ({app.duration * 0.25:.1f} hours)")
        print(f"  Priority: {app.priority}")
        print(f"  Type: {app.appliance_type.value}")
        print(f"  Pin: {app.pin_number}")
        print(f"  Feasible start slots: {len(app.get_feasible_slots())}")
        print(f"  Daily energy: {app.get_energy_consumption():.2f} kWh")
        print()
    
    # Test time conversions
    print("Time Slot Conversions:")
    print(f"Slot 0: {slot_to_time_string(0)}")
    print(f"Slot 72: {slot_to_time_string(72)}")
    print(f"Slot 95: {slot_to_time_string(95)}")
    print(f"Time 18:30 -> Slot: {time_string_to_slot('18:30')}")