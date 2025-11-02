"""
Multiple Knapsack Problem Solver for Smart Energy Scheduling
Implements MKP optimization for optimal appliance scheduling across time slots.
"""

import numpy as np
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import logging
from ortools.algorithms.python import knapsack_solver
from ortools.linear_solver import pywraplp
from appliances import Appliance, ApplianceManager
from rule_based import ScheduleResult

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class MKPItem:
    """Represents an item for Multiple Knapsack Problem."""
    appliance_name: str
    start_slot: int
    value: float  # Negative cost (profit)
    weight: float  # Power consumption
    duration: int
    priority: int

class MultipleKnapsackSolver:
    """
    Solves Multiple Knapsack Problem for optimal appliance scheduling.
    Each time slot is a knapsack with capacity constraint.
    Each appliance operation is an item with value (negative cost) and weight (power).
    """
    
    def __init__(self, appliance_manager: ApplianceManager):
        self.appliance_manager = appliance_manager
        self.MAX_LOAD_PER_SLOT = 3000  # Watts (circuit breaker limit)
        self.NUM_TIME_SLOTS = 96
        
    def solve_mkp_serial(self, 
                        remaining_appliances: List[Appliance],
                        pricing_profile: List[float],
                        renewable_profile: List[float] = None,
                        existing_load: List[float] = None) -> Dict[str, List[int]]:
        """
        Solve MKP for serial items (MKSI) - appliances that can't run simultaneously.
        Uses greedy approach: sort by priority, place in cheapest valid window.
        """
        if renewable_profile is None:
            renewable_profile = [0.0] * 96
        if existing_load is None:
            existing_load = [0.0] * 96
        
        current_load = existing_load.copy()
        schedule = {}
        
        # Sort appliances by priority (highest first)
        sorted_appliances = sorted(remaining_appliances, 
                                 key=lambda x: x.priority, reverse=True)
        
        for appliance in sorted_appliances:
            best_start = self._find_best_start_slot(
                appliance, pricing_profile, renewable_profile, current_load
            )
            
            if best_start is not None:
                # Schedule the appliance
                slots = list(range(best_start, best_start + appliance.duration))
                schedule[appliance.name] = slots
                
                # Update load
                for slot in slots:
                    if slot < 96:
                        current_load[slot] += appliance.power_consumption
                
                logger.info(f"MKSI scheduled {appliance.name} at slot {best_start}")
            else:
                logger.warning(f"MKSI could not schedule {appliance.name}")
        
        return schedule
    
    def solve_mkp_parallel(self,
                          remaining_appliances: List[Appliance],
                          pricing_profile: List[float],
                          renewable_profile: List[float] = None,
                          existing_load: List[float] = None) -> Dict[str, List[int]]:
        """
        Solve MKP for parallel items (MKPI) - appliances that can run simultaneously.
        Uses OR-Tools CBC solver for optimal solution.
        """
        if renewable_profile is None:
            renewable_profile = [0.0] * 96
        if existing_load is None:
            existing_load = [0.0] * 96
        
        if not remaining_appliances:
            return {}
        
        # Create MKP items (all possible start times for each appliance)
        items = self._create_mkp_items(remaining_appliances, pricing_profile, renewable_profile)
        
        if not items:
            logger.warning("No valid items for MKPI")
            return {}
        
        # Solve using OR-Tools
        solution = self._solve_with_ortools(items, existing_load)
        
        # Convert solution back to schedule format
        schedule = self._decode_mkp_solution(solution, items)
        
        logger.info(f"MKPI scheduled {len(schedule)} appliances")
        return schedule
    
    def _find_best_start_slot(self,
                             appliance: Appliance,
                             pricing_profile: List[float],
                             renewable_profile: List[float],
                             current_load: List[float]) -> Optional[int]:
        """Find the best start slot for an appliance using greedy cost minimization."""
        
        feasible_starts = appliance.get_feasible_slots()
        best_cost = float('inf')
        best_start = None
        
        for start_slot in feasible_starts:
            # Check if we can fit the appliance
            can_fit = True
            total_cost = 0.0
            
            for i in range(appliance.duration):
                slot = start_slot + i
                if slot >= 96:
                    can_fit = False
                    break
                
                # Check capacity constraint
                if current_load[slot] + appliance.power_consumption > self.MAX_LOAD_PER_SLOT:
                    can_fit = False
                    break
                
                # Calculate cost with renewable offset
                net_price = pricing_profile[slot]
                renewable_offset = min(renewable_profile[slot], 
                                     appliance.power_consumption / 1000)
                energy_cost = max(0, (appliance.power_consumption / 1000 - renewable_offset))
                slot_cost = energy_cost * net_price * 0.25  # 15-minute slot
                
                # Add comfort penalty
                if (appliance.user_preferred_slots and 
                    slot not in appliance.user_preferred_slots):
                    slot_cost += appliance.comfort_penalty
                
                total_cost += slot_cost
            
            if can_fit and total_cost < best_cost:
                best_cost = total_cost
                best_start = start_slot
        
        return best_start
    
    def _create_mkp_items(self,
                         appliances: List[Appliance],
                         pricing_profile: List[float],
                         renewable_profile: List[float]) -> List[MKPItem]:
        """Create MKP items for all valid appliance start times."""
        items = []
        
        for appliance in appliances:
            feasible_starts = appliance.get_feasible_slots()
            
            for start_slot in feasible_starts:
                # Calculate value (negative cost = profit)
                total_cost = 0.0
                valid_item = True
                
                for i in range(appliance.duration):
                    slot = start_slot + i
                    if slot >= 96:
                        valid_item = False
                        break
                    
                    # Calculate cost with renewable offset
                    net_price = pricing_profile[slot]
                    renewable_offset = min(renewable_profile[slot],
                                         appliance.power_consumption / 1000)
                    energy_cost = max(0, (appliance.power_consumption / 1000 - renewable_offset))
                    slot_cost = energy_cost * net_price * 0.25
                    
                    # Add comfort penalty
                    if (appliance.user_preferred_slots and 
                        slot not in appliance.user_preferred_slots):
                        slot_cost += appliance.comfort_penalty
                    
                    total_cost += slot_cost
                
                if valid_item:
                    # Value is negative cost (higher value = lower cost)
                    value = -total_cost + appliance.priority * 0.1  # Priority bonus
                    
                    item = MKPItem(
                        appliance_name=appliance.name,
                        start_slot=start_slot,
                        value=value,
                        weight=appliance.power_consumption,
                        duration=appliance.duration,
                        priority=appliance.priority
                    )
                    items.append(item)
        
        return items
    
    def _solve_with_ortools(self,
                           items: List[MKPItem],
                           existing_load: List[float]) -> List[bool]:
        """Solve MKP using OR-Tools CBC solver."""
        
        # Create solver
        solver = pywraplp.Solver.CreateSolver('CBC')
        if not solver:
            logger.error("Failed to create OR-Tools solver")
            return [False] * len(items)
        
        # Decision variables: x[i] = 1 if item i is selected
        x = {}
        for i in range(len(items)):
            x[i] = solver.IntVar(0, 1, f'x[{i}]')
        
        # Capacity constraints: one constraint per time slot
        for slot in range(96):
            constraint = solver.Constraint(0, self.MAX_LOAD_PER_SLOT - existing_load[slot])
            
            for i, item in enumerate(items):
                # Check if this item uses this time slot
                if (item.start_slot <= slot < item.start_slot + item.duration):
                    constraint.SetCoefficient(x[i], item.weight)
        
        # Conflict constraints: each appliance can be scheduled at most once
        appliance_vars = {}
        for i, item in enumerate(items):
            if item.appliance_name not in appliance_vars:
                appliance_vars[item.appliance_name] = []
            appliance_vars[item.appliance_name].append(x[i])
        
        for appliance_name, vars_list in appliance_vars.items():
            constraint = solver.Constraint(0, 1)
            for var in vars_list:
                constraint.SetCoefficient(var, 1)
        
        # Objective: maximize value (minimize cost)
        objective = solver.Objective()
        for i, item in enumerate(items):
            objective.SetCoefficient(x[i], item.value)
        objective.SetMaximization()
        
        # Solve
        status = solver.Solve()
        
        # Extract solution
        solution = []
        if status == pywraplp.Solver.OPTIMAL or status == pywraplp.Solver.FEASIBLE:
            for i in range(len(items)):
                solution.append(bool(x[i].solution_value()))
            
            total_value = solver.Objective().Value()
            logger.info(f"MKP solved with objective value: {total_value:.2f}")
        else:
            logger.warning("MKP solver failed to find solution")
            solution = [False] * len(items)
        
        return solution
    
    def _decode_mkp_solution(self,
                           solution: List[bool],
                           items: List[MKPItem]) -> Dict[str, List[int]]:
        """Convert MKP solution back to appliance schedule format."""
        schedule = {}
        
        for i, selected in enumerate(solution):
            if selected:
                item = items[i]
                slots = list(range(item.start_slot, item.start_slot + item.duration))
                schedule[item.appliance_name] = slots
        
        return schedule
    
    def solve_hybrid_mkp(self,
                        remaining_appliances: List[Appliance],
                        pricing_profile: List[float],
                        renewable_profile: List[float] = None,
                        existing_load: List[float] = None) -> Dict[str, List[int]]:
        """
        Hybrid approach: MKSI for high-priority, MKPI for remaining appliances.
        """
        if renewable_profile is None:
            renewable_profile = [0.0] * 96
        if existing_load is None:
            existing_load = [0.0] * 96
        
        current_load = existing_load.copy()
        schedule = {}
        
        # Split appliances by priority
        HIGH_PRIORITY_THRESHOLD = 7
        high_priority = [app for app in remaining_appliances if app.priority >= HIGH_PRIORITY_THRESHOLD]
        low_priority = [app for app in remaining_appliances if app.priority < HIGH_PRIORITY_THRESHOLD]
        
        # Phase 1: MKSI for high-priority appliances
        if high_priority:
            mksi_schedule = self.solve_mkp_serial(
                high_priority, pricing_profile, renewable_profile, current_load
            )
            schedule.update(mksi_schedule)
            
            # Update load with MKSI results
            for app_name, slots in mksi_schedule.items():
                appliance = self.appliance_manager.get_appliance_by_name(app_name)
                if appliance:
                    for slot in slots:
                        if slot < 96:
                            current_load[slot] += appliance.power_consumption
        
        # Phase 2: MKPI for remaining appliances
        if low_priority:
            mkpi_schedule = self.solve_mkp_parallel(
                low_priority, pricing_profile, renewable_profile, current_load
            )
            schedule.update(mkpi_schedule)
        
        logger.info(f"Hybrid MKP scheduled {len(schedule)} appliances total")
        return schedule
    
    def evaluate_schedule_cost(self,
                              schedule: Dict[str, List[int]],
                              pricing_profile: List[float],
                              renewable_profile: List[float] = None) -> float:
        """Calculate total cost of a schedule."""
        if renewable_profile is None:
            renewable_profile = [0.0] * 96
        
        total_cost = 0.0
        
        for app_name, slots in schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                for slot in slots:
                    if 0 <= slot < 96:
                        # Calculate cost with renewable offset
                        net_price = pricing_profile[slot]
                        renewable_offset = min(renewable_profile[slot],
                                             appliance.power_consumption / 1000)
                        energy_cost = max(0, (appliance.power_consumption / 1000 - renewable_offset))
                        slot_cost = energy_cost * net_price * 0.25
                        total_cost += slot_cost
        
        return total_cost

# Utility functions for testing and validation
def validate_schedule(schedule: Dict[str, List[int]], 
                     appliance_manager: ApplianceManager,
                     max_load: float = 3000) -> Dict[str, any]:
    """Validate a schedule against constraints."""
    
    issues = []
    load_per_slot = [0.0] * 96
    
    # Check load constraints
    for app_name, slots in schedule.items():
        appliance = appliance_manager.get_appliance_by_name(app_name)
        if not appliance:
            issues.append(f"Unknown appliance: {app_name}")
            continue
        
        # Check slot validity
        for slot in slots:
            if not 0 <= slot < 96:
                issues.append(f"{app_name}: invalid slot {slot}")
            else:
                load_per_slot[slot] += appliance.power_consumption
        
        # Check duration
        if len(slots) != appliance.duration:
            issues.append(f"{app_name}: duration mismatch ({len(slots)} vs {appliance.duration})")
        
        # Check continuity
        if slots != list(range(min(slots), max(slots) + 1)):
            issues.append(f"{app_name}: non-continuous slots")
    
    # Check load limits
    overloaded_slots = [i for i, load in enumerate(load_per_slot) if load > max_load]
    if overloaded_slots:
        issues.append(f"Overloaded slots: {overloaded_slots[:5]}...")
    
    return {
        'valid': len(issues) == 0,
        'issues': issues,
        'peak_load': max(load_per_slot),
        'load_per_slot': load_per_slot
    }

# Sample usage and testing
if __name__ == "__main__":
    from rule_based import create_sample_pricing_profile, create_sample_renewable_profile
    
    # Create test environment
    manager = ApplianceManager()
    mkp_solver = MultipleKnapsackSolver(manager)
    
    # Get test data
    pricing = create_sample_pricing_profile()
    renewable = create_sample_renewable_profile()
    remaining_apps = [app for app in manager.get_shiftable_appliances()]
    
    print("Multiple Knapsack Problem Solver Test")
    print("=" * 50)
    
    # Test MKSI
    print("Testing MKSI (Serial Items):")
    mksi_schedule = mkp_solver.solve_mkp_serial(remaining_apps, pricing, renewable)
    mksi_cost = mkp_solver.evaluate_schedule_cost(mksi_schedule, pricing, renewable)
    print(f"  Scheduled {len(mksi_schedule)} appliances")
    print(f"  Total cost: ${mksi_cost:.2f}")
    
    # Test MKPI
    print("\nTesting MKPI (Parallel Items):")
    mkpi_schedule = mkp_solver.solve_mkp_parallel(remaining_apps, pricing, renewable)
    mkpi_cost = mkp_solver.evaluate_schedule_cost(mkpi_schedule, pricing, renewable)
    print(f"  Scheduled {len(mkpi_schedule)} appliances")
    print(f"  Total cost: ${mkpi_cost:.2f}")
    
    # Test Hybrid
    print("\nTesting Hybrid MKP:")
    hybrid_schedule = mkp_solver.solve_hybrid_mkp(remaining_apps, pricing, renewable)
    hybrid_cost = mkp_solver.evaluate_schedule_cost(hybrid_schedule, pricing, renewable)
    print(f"  Scheduled {len(hybrid_schedule)} appliances")
    print(f"  Total cost: ${hybrid_cost:.2f}")
    
    # Validate best schedule
    best_schedule = min(
        [(mksi_schedule, mksi_cost), (mkpi_schedule, mkpi_cost), (hybrid_schedule, hybrid_cost)],
        key=lambda x: x[1]
    )[0]
    
    validation = validate_schedule(best_schedule, manager)
    print(f"\nBest Schedule Validation:")
    print(f"  Valid: {validation['valid']}")
    print(f"  Peak load: {validation['peak_load']:.0f}W")
    if validation['issues']:
        print(f"  Issues: {validation['issues'][:3]}")