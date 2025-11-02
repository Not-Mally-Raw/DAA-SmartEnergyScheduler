"""
Rule-Based Scheduler for Smart Energy System
Implements fast heuristic scheduling for non-shiftable and high-priority appliances.
"""

import numpy as np
from typing import List, Dict, Tuple, Set
from dataclasses import dataclass
from appliances import Appliance, ApplianceManager, ApplianceType
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ScheduleResult:
    """Result of scheduling operation."""
    appliance_schedules: Dict[str, List[int]]  # appliance_name -> list of time slots
    total_cost: float
    peak_load: float
    peak_to_average_ratio: float
    successful_schedules: int
    failed_schedules: List[str]

class RuleBasedScheduler:
    """
    Fast rule-based scheduler that handles:
    1. Non-shiftable appliances (fixed schedules)
    2. High-priority shiftable appliances (greedy scheduling)
    """
    
    def __init__(self, appliance_manager: ApplianceManager):
        self.appliance_manager = appliance_manager
        self.MAX_LOAD_PER_SLOT = 3000  # Watts (circuit breaker limit)
        self.HIGH_PRIORITY_THRESHOLD = 7
        
    def schedule_appliances(self, 
                          pricing_profile: List[float],
                          renewable_profile: List[float] = None,
                          existing_schedule: Dict[str, List[int]] = None) -> ScheduleResult:
        """
        Main scheduling function using rule-based approach.
        
        Args:
            pricing_profile: List of 96 electricity prices ($/kWh)
            renewable_profile: List of 96 renewable generation values (kW)
            existing_schedule: Previously scheduled appliances to respect
            
        Returns:
            ScheduleResult with appliance schedules and metrics
        """
        if len(pricing_profile) != 96:
            raise ValueError("Pricing profile must have exactly 96 time slots")
        
        if renewable_profile is None:
            renewable_profile = [0.0] * 96
        
        if existing_schedule is None:
            existing_schedule = {}
        
        # Initialize load tracking
        load_per_slot = [0.0] * 96
        
        # Apply existing schedules to load tracking
        for app_name, slots in existing_schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                for slot in slots:
                    if 0 <= slot < 96:
                        load_per_slot[slot] += appliance.power_consumption
        
        # Initialize result containers
        final_schedule = existing_schedule.copy()
        failed_schedules = []
        
        # Step 1: Schedule non-shiftable appliances
        non_shiftable_apps = self.appliance_manager.get_non_shiftable_appliances()
        for appliance in non_shiftable_apps:
            if appliance.name not in final_schedule:
                success = self._schedule_non_shiftable(
                    appliance, load_per_slot, final_schedule
                )
                if not success:
                    failed_schedules.append(appliance.name)
        
        # Step 2: Schedule high-priority shiftable appliances
        shiftable_apps = self.appliance_manager.get_shiftable_appliances()
        high_priority_apps = [
            app for app in shiftable_apps 
            if app.priority >= self.HIGH_PRIORITY_THRESHOLD and app.name not in final_schedule
        ]
        
        for appliance in sorted(high_priority_apps, key=lambda x: x.priority, reverse=True):
            success = self._schedule_high_priority_shiftable(
                appliance, pricing_profile, renewable_profile, load_per_slot, final_schedule
            )
            if not success:
                failed_schedules.append(appliance.name)
        
        # Calculate metrics
        total_cost = self._calculate_total_cost(final_schedule, pricing_profile)
        peak_load = max(load_per_slot)
        avg_load = sum(load_per_slot) / len(load_per_slot)
        par = peak_load / avg_load if avg_load > 0 else float('inf')
        
        logger.info(f"Rule-based scheduling completed: {len(final_schedule)} appliances scheduled, "
                   f"{len(failed_schedules)} failed")
        
        return ScheduleResult(
            appliance_schedules=final_schedule,
            total_cost=total_cost,
            peak_load=peak_load,
            peak_to_average_ratio=par,
            successful_schedules=len(final_schedule),
            failed_schedules=failed_schedules
        )
    
    def _schedule_non_shiftable(self, 
                               appliance: Appliance, 
                               load_per_slot: List[float],
                               final_schedule: Dict[str, List[int]]) -> bool:
        """Schedule non-shiftable appliances in their required time windows."""
        
        # For non-shiftable appliances, use their preferred slots or earliest start
        if appliance.user_preferred_slots:
            start_slot = appliance.user_preferred_slots[0]
        else:
            start_slot = appliance.earliest_start
        
        # Check if we can fit the appliance
        schedule_slots = []
        for i in range(appliance.duration):
            slot = start_slot + i
            if slot >= 96:  # Overflow beyond day
                logger.warning(f"Non-shiftable appliance {appliance.name} overflows day boundary")
                return False
            
            # Check load constraint
            if load_per_slot[slot] + appliance.power_consumption > self.MAX_LOAD_PER_SLOT:
                logger.warning(f"Load constraint violated for {appliance.name} at slot {slot}")
                return False
            
            schedule_slots.append(slot)
        
        # Apply the schedule
        for slot in schedule_slots:
            load_per_slot[slot] += appliance.power_consumption
        
        final_schedule[appliance.name] = schedule_slots
        logger.info(f"Scheduled non-shiftable {appliance.name} at slots {schedule_slots[:3]}..."
                   f"({len(schedule_slots)} total)")
        return True
    
    def _schedule_high_priority_shiftable(self,
                                        appliance: Appliance,
                                        pricing_profile: List[float],
                                        renewable_profile: List[float],
                                        load_per_slot: List[float],
                                        final_schedule: Dict[str, List[int]]) -> bool:
        """Schedule high-priority shiftable appliances using greedy cost optimization."""
        
        feasible_starts = appliance.get_feasible_slots()
        best_cost = float('inf')
        best_schedule = None
        
        # Try each feasible start time
        for start_slot in feasible_starts:
            # Check if we can fit the entire duration
            can_schedule = True
            total_cost = 0.0
            schedule_slots = []
            
            for i in range(appliance.duration):
                slot = start_slot + i
                if slot >= 96:  # Beyond day boundary
                    can_schedule = False
                    break
                
                # Check load constraint
                if load_per_slot[slot] + appliance.power_consumption > self.MAX_LOAD_PER_SLOT:
                    can_schedule = False
                    break
                
                # Calculate cost (net of renewable generation)
                net_price = pricing_profile[slot]
                renewable_offset = min(renewable_profile[slot], appliance.power_consumption / 1000)
                net_cost = max(0, (appliance.power_consumption / 1000 - renewable_offset)) * net_price * 0.25
                
                # Add comfort penalty if not in preferred slots
                if (appliance.user_preferred_slots and 
                    slot not in appliance.user_preferred_slots):
                    net_cost += appliance.comfort_penalty
                
                total_cost += net_cost
                schedule_slots.append(slot)
            
            if can_schedule and total_cost < best_cost:
                best_cost = total_cost
                best_schedule = schedule_slots
        
        # Apply best schedule if found
        if best_schedule:
            for slot in best_schedule:
                load_per_slot[slot] += appliance.power_consumption
            
            final_schedule[appliance.name] = best_schedule
            logger.info(f"Scheduled high-priority {appliance.name} at slots {best_schedule[:3]}..."
                       f"({len(best_schedule)} total), cost: ${best_cost:.2f}")
            return True
        else:
            logger.warning(f"Could not schedule high-priority appliance {appliance.name}")
            return False
    
    def _calculate_total_cost(self, 
                            schedule: Dict[str, List[int]], 
                            pricing_profile: List[float]) -> float:
        """Calculate total electricity cost for the schedule."""
        total_cost = 0.0
        
        for app_name, slots in schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                for slot in slots:
                    if 0 <= slot < 96:
                        energy_kwh = (appliance.power_consumption * 0.25) / 1000  # 15min to hour
                        cost = energy_kwh * pricing_profile[slot]
                        total_cost += cost
        
        return total_cost
    
    def get_remaining_appliances(self, 
                               current_schedule: Dict[str, List[int]]) -> List[Appliance]:
        """Get appliances that still need to be scheduled."""
        scheduled_names = set(current_schedule.keys())
        all_appliances = self.appliance_manager.appliances
        
        return [
            app for app in all_appliances 
            if app.name not in scheduled_names and app.is_shiftable()
        ]
    
    def estimate_schedule_quality(self, schedule: Dict[str, List[int]]) -> Dict[str, float]:
        """Estimate quality metrics for a schedule."""
        # Calculate load distribution
        load_per_slot = [0.0] * 96
        
        for app_name, slots in schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                for slot in slots:
                    if 0 <= slot < 96:
                        load_per_slot[slot] += appliance.power_consumption
        
        # Calculate metrics
        peak_load = max(load_per_slot) if load_per_slot else 0
        avg_load = sum(load_per_slot) / len(load_per_slot) if load_per_slot else 0
        par = peak_load / avg_load if avg_load > 0 else float('inf')
        
        # Load factor (how evenly distributed the load is)
        load_std = np.std(load_per_slot)
        load_factor = 1.0 / (1.0 + load_std / max(avg_load, 1))
        
        return {
            'peak_load': peak_load,
            'average_load': avg_load,
            'peak_to_average_ratio': par,
            'load_factor': load_factor,
            'load_std_dev': load_std
        }

# Utility functions for rule-based scheduling
def create_sample_pricing_profile() -> List[float]:
    """Create a sample Time-of-Use pricing profile."""
    # Base price: $0.12/kWh
    # Off-peak (11PM-6AM): $0.08/kWh
    # Mid-peak (6AM-5PM, 9PM-11PM): $0.12/kWh  
    # On-peak (5PM-9PM): $0.25/kWh
    
    pricing = []
    for slot in range(96):
        hour = slot // 4
        
        if 23 <= hour or hour < 6:  # Off-peak: 11PM-6AM
            price = 0.08
        elif 17 <= hour < 21:  # On-peak: 5PM-9PM
            price = 0.25
        else:  # Mid-peak: 6AM-5PM, 9PM-11PM
            price = 0.12
        
        pricing.append(price)
    
    return pricing

def create_sample_renewable_profile() -> List[float]:
    """Create a sample solar generation profile (kW)."""
    renewable = []
    for slot in range(96):
        hour = slot // 4
        minute = (slot % 4) * 15
        
        # Solar generation: 6AM-7PM with peak at noon
        if 6 <= hour <= 19:
            # Simplified sine wave for solar generation
            progress = (hour - 6) + minute / 60
            peak_hour = 7  # Peak at 1PM (hour 13 - 6 = 7)
            if progress <= peak_hour:
                generation = 2.0 * (progress / peak_hour)  # Ramp up
            else:
                generation = 2.0 * (1 - (progress - peak_hour) / peak_hour)  # Ramp down
            
            generation = max(0, generation)
        else:
            generation = 0.0
        
        renewable.append(generation)
    
    return renewable

# Sample usage and testing
if __name__ == "__main__":
    # Create test environment
    manager = ApplianceManager()
    scheduler = RuleBasedScheduler(manager)
    
    # Create sample profiles
    pricing = create_sample_pricing_profile()
    renewable = create_sample_renewable_profile()
    
    print("Running Rule-Based Scheduler Test")
    print("=" * 50)
    
    # Run scheduling
    result = scheduler.schedule_appliances(pricing, renewable)
    
    # Print results
    print(f"Scheduling Results:")
    print(f"  Successfully scheduled: {result.successful_schedules} appliances")
    print(f"  Failed to schedule: {len(result.failed_schedules)} appliances")
    print(f"  Total cost: ${result.total_cost:.2f}")
    print(f"  Peak load: {result.peak_load:.0f}W")
    print(f"  Peak-to-Average Ratio: {result.peak_to_average_ratio:.2f}")
    
    if result.failed_schedules:
        print(f"  Failed appliances: {', '.join(result.failed_schedules)}")
    
    print(f"\nDetailed Schedule:")
    for app_name, slots in result.appliance_schedules.items():
        print(f"  {app_name}: {len(slots)} slots")
        if slots:
            from appliances import slot_to_time_string
            start_time = slot_to_time_string(slots[0])
            end_time = slot_to_time_string(slots[-1])
            print(f"    Time: {start_time} - {end_time}")
    
    # Test quality estimation
    quality = scheduler.estimate_schedule_quality(result.appliance_schedules)
    print(f"\nSchedule Quality Metrics:")
    for metric, value in quality.items():
        print(f"  {metric}: {value:.2f}")