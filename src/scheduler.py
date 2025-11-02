"""
Main Smart Energy Scheduler Engine
Integrates rule-based, MKP, ML, and enhanced algorithms for optimal appliance scheduling.
"""

import numpy as np
from typing import List, Dict, Tuple, Optional, Union
from dataclasses import dataclass
from enum import Enum
import logging
import time
import json
from datetime import datetime, timedelta

from appliances import Appliance, ApplianceManager, slot_to_time_string
from rule_based import RuleBasedScheduler, ScheduleResult, create_sample_pricing_profile, create_sample_renewable_profile
from knapsack_solver import MultipleKnapsackSolver, validate_schedule
from ml_model import MLSchedulingModel

# Import enhanced algorithms from notebook
try:
    from enhanced_algorithms import EnhancedSmartEnergyScheduler, OptimizationResult
    enhanced_available = True
except ImportError:
    enhanced_available = False
    print("Enhanced algorithms not available")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SchedulingMode(Enum):
    RULE_BASED = "rule_based"
    MKP_ONLY = "mkp_only"
    ML_ONLY = "ml_only"
    HYBRID_RULE_MKP = "hybrid_rule_mkp"
    HYBRID_RULE_ML = "hybrid_rule_ml"
    ENHANCED_DP = "enhanced_dp"
    ENHANCED_GA = "enhanced_ga"
    ADAPTIVE = "adaptive"

@dataclass
class SchedulingMetrics:
    """Comprehensive metrics for schedule evaluation."""
    total_cost: float
    peak_load: float
    peak_to_average_ratio: float
    load_factor: float
    renewable_utilization: float
    user_comfort_score: float
    computation_time: float
    success_rate: float
    cost_savings_percent: float

@dataclass
class SchedulingResult:
    """Complete result of scheduling operation."""
    schedule: Dict[str, List[int]]
    metrics: SchedulingMetrics
    mode_used: SchedulingMode
    failed_appliances: List[str]
    load_profile: List[float]
    timestamp: datetime

class SmartEnergyScheduler:
    """
    Main scheduler that integrates multiple scheduling approaches:
    1. Rule-Based: Fast heuristic scheduling
    2. MKP: Optimal mathematical programming
    3. ML: Fast learned scheduling from historical data
    """
    
    def __init__(self, appliance_manager: ApplianceManager):
        self.appliance_manager = appliance_manager
        
        # Initialize schedulers
        self.rule_scheduler = RuleBasedScheduler(appliance_manager)
        self.mkp_solver = MultipleKnapsackSolver(appliance_manager)
        self.ml_model = MLSchedulingModel(appliance_manager)
        
        # Initialize enhanced scheduler if available
        if enhanced_available:
            self.enhanced_scheduler = EnhancedSmartEnergyScheduler()
            logger.info("✓ Enhanced algorithms loaded from notebook")
        else:
            self.enhanced_scheduler = None
            logger.warning("Enhanced algorithms not available")
        
        # Configuration
        self.default_mode = SchedulingMode.ADAPTIVE
        self.ml_model_path = None
        self.performance_history = []
        
        # Constraints
        self.MAX_LOAD_PER_SLOT = 3000  # Watts
        self.MAX_COMPUTATION_TIME = 0.2  # 200ms target
        
        # Adaptive parameters
        self.mode_performance = {
            SchedulingMode.RULE_BASED: {'avg_cost': 0, 'avg_time': 0, 'count': 0},
            SchedulingMode.MKP_ONLY: {'avg_cost': 0, 'avg_time': 0, 'count': 0},
            SchedulingMode.ML_ONLY: {'avg_cost': 0, 'avg_time': 0, 'count': 0},
            SchedulingMode.HYBRID_RULE_MKP: {'avg_cost': 0, 'avg_time': 0, 'count': 0},
            SchedulingMode.HYBRID_RULE_ML: {'avg_cost': 0, 'avg_time': 0, 'count': 0},
            SchedulingMode.ENHANCED_DP: {'avg_cost': 0, 'avg_time': 0, 'count': 0},
            SchedulingMode.ENHANCED_GA: {'avg_cost': 0, 'avg_time': 0, 'count': 0}
        }
    
    def schedule_appliances(self,
                          pricing_profile: List[float],
                          renewable_profile: Optional[List[float]] = None,
                          mode: SchedulingMode = None,
                          existing_schedule: Optional[Dict[str, List[int]]] = None) -> SchedulingResult:
        """
        Main scheduling function that dispatches to appropriate algorithm.
        
        Args:
            pricing_profile: List of 96 electricity prices ($/kWh)
            renewable_profile: List of 96 renewable generation values (kW)
            mode: Scheduling mode to use (default: adaptive)
            existing_schedule: Previously scheduled appliances
            
        Returns:
            SchedulingResult with complete schedule and metrics
        """
        start_time = time.time()
        
        if len(pricing_profile) != 96:
            raise ValueError("Pricing profile must have exactly 96 time slots")
        
        if renewable_profile is None:
            renewable_profile = [0.0] * 96
        
        if mode is None:
            mode = self._select_adaptive_mode(pricing_profile, renewable_profile)
        
        if existing_schedule is None:
            existing_schedule = {}
        
        logger.info(f"Starting scheduling with mode: {mode.value}")
        
        try:
            # Dispatch to appropriate scheduler
            if mode == SchedulingMode.RULE_BASED:
                result = self._schedule_rule_based(pricing_profile, renewable_profile, existing_schedule)
            
            elif mode == SchedulingMode.MKP_ONLY:
                result = self._schedule_mkp_only(pricing_profile, renewable_profile, existing_schedule)
            
            elif mode == SchedulingMode.ML_ONLY:
                result = self._schedule_ml_only(pricing_profile, renewable_profile, existing_schedule)
            
            elif mode == SchedulingMode.HYBRID_RULE_MKP:
                result = self._schedule_hybrid_rule_mkp(pricing_profile, renewable_profile, existing_schedule)
            
            elif mode == SchedulingMode.HYBRID_RULE_ML:
                result = self._schedule_hybrid_rule_ml(pricing_profile, renewable_profile, existing_schedule)
            
            elif mode == SchedulingMode.ENHANCED_DP:
                result = self._schedule_enhanced_dp(pricing_profile, renewable_profile, existing_schedule)
            
            elif mode == SchedulingMode.ENHANCED_GA:
                result = self._schedule_enhanced_ga(pricing_profile, renewable_profile, existing_schedule)
            
            elif mode == SchedulingMode.ADAPTIVE:
                result = self._schedule_adaptive(pricing_profile, renewable_profile, existing_schedule)
            
            else:
                raise ValueError(f"Unknown scheduling mode: {mode}")
            
            computation_time = time.time() - start_time
            
            # Calculate comprehensive metrics
            metrics = self._calculate_metrics(
                result['schedule'], pricing_profile, renewable_profile, computation_time
            )
            
            # Create final result
            final_result = SchedulingResult(
                schedule=result['schedule'],
                metrics=metrics,
                mode_used=mode,
                failed_appliances=result.get('failed_appliances', []),
                load_profile=self._calculate_load_profile(result['schedule']),
                timestamp=datetime.now()
            )
            
            # Update performance tracking
            self._update_performance_history(final_result)
            
            logger.info(f"Scheduling completed in {computation_time:.3f}s using {mode.value}")
            logger.info(f"Total cost: ${metrics.total_cost:.2f}, PAR: {metrics.peak_to_average_ratio:.2f}")
            
            return final_result
        
        except Exception as e:
            logger.error(f"Scheduling failed: {str(e)}")
            # Return fallback schedule
            return self._create_fallback_schedule(pricing_profile, renewable_profile, existing_schedule)
    
    def _schedule_rule_based(self, pricing_profile, renewable_profile, existing_schedule):
        """Schedule using pure rule-based approach."""
        result = self.rule_scheduler.schedule_appliances(
            pricing_profile, renewable_profile, existing_schedule
        )
        return {
            'schedule': result.appliance_schedules,
            'failed_appliances': result.failed_schedules
        }
    
    def _schedule_mkp_only(self, pricing_profile, renewable_profile, existing_schedule):
        """Schedule using pure MKP approach."""
        # Get existing load
        existing_load = self._calculate_existing_load(existing_schedule)
        
        # Get remaining appliances
        remaining_apps = self._get_remaining_appliances(existing_schedule)
        
        # Solve MKP
        mkp_schedule = self.mkp_solver.solve_hybrid_mkp(
            remaining_apps, pricing_profile, renewable_profile, existing_load
        )
        
        # Combine with existing schedule
        final_schedule = existing_schedule.copy()
        final_schedule.update(mkp_schedule)
        
        return {'schedule': final_schedule, 'failed_appliances': []}
    
    def _schedule_ml_only(self, pricing_profile, renewable_profile, existing_schedule):
        """Schedule using pure ML approach."""
        if self.ml_model.model is None:
            logger.warning("ML model not trained, falling back to rule-based")
            return self._schedule_rule_based(pricing_profile, renewable_profile, existing_schedule)
        
        # Get existing load
        existing_load = self._calculate_existing_load(existing_schedule)
        
        # Predict schedule
        ml_schedule = self.ml_model.predict_appliance_schedule(
            pricing_profile, renewable_profile, existing_load
        )
        
        # Combine with existing schedule
        final_schedule = existing_schedule.copy()
        final_schedule.update(ml_schedule)
        
        return {'schedule': final_schedule, 'failed_appliances': []}
    
    def _schedule_hybrid_rule_mkp(self, pricing_profile, renewable_profile, existing_schedule):
        """Hybrid approach: Rule-based for urgent, MKP for optimization."""
        # Phase 1: Rule-based for non-shiftable and high-priority
        rule_result = self.rule_scheduler.schedule_appliances(
            pricing_profile, renewable_profile, existing_schedule
        )
        
        current_schedule = rule_result.appliance_schedules
        current_load = self._calculate_load_profile(current_schedule)
        
        # Phase 2: MKP for remaining shiftable appliances
        remaining_apps = self._get_remaining_appliances(current_schedule)
        low_priority_apps = [app for app in remaining_apps if app.priority < 7]
        
        if low_priority_apps:
            mkp_schedule = self.mkp_solver.solve_mkp_parallel(
                low_priority_apps, pricing_profile, renewable_profile, current_load
            )
            current_schedule.update(mkp_schedule)
        
        return {
            'schedule': current_schedule,
            'failed_appliances': rule_result.failed_schedules
        }
    
    def _schedule_hybrid_rule_ml(self, pricing_profile, renewable_profile, existing_schedule):
        """Hybrid approach: Rule-based for urgent, ML for optimization."""
        if self.ml_model.model is None:
            logger.warning("ML model not available, using rule-MKP hybrid")
            return self._schedule_hybrid_rule_mkp(pricing_profile, renewable_profile, existing_schedule)
        
        # Phase 1: Rule-based for non-shiftable and high-priority
        rule_result = self.rule_scheduler.schedule_appliances(
            pricing_profile, renewable_profile, existing_schedule
        )
        
        current_schedule = rule_result.appliance_schedules
        current_load = self._calculate_load_profile(current_schedule)
        
        # Phase 2: ML for remaining appliances
        remaining_apps = self._get_remaining_appliances(current_schedule)
        if remaining_apps:
            # Filter out already scheduled appliances for ML prediction
            ml_schedule = self.ml_model.predict_appliance_schedule(
                pricing_profile, renewable_profile, current_load
            )
            
            # Only add appliances that aren't already scheduled
            for app_name, slots in ml_schedule.items():
                if app_name not in current_schedule:
                    current_schedule[app_name] = slots
        
        return {
            'schedule': current_schedule,
            'failed_appliances': rule_result.failed_schedules
        }
    
    def _schedule_enhanced_dp(self, pricing_profile, renewable_profile, existing_schedule):
        """Enhanced Dynamic Programming from notebook."""
        if not enhanced_available or not self.enhanced_scheduler:
            logger.warning("Enhanced DP not available, falling back to MKP")
            return self._schedule_mkp_only(pricing_profile, renewable_profile, existing_schedule)
        
        try:
            # Generate dataset compatible with enhanced scheduler
            self.enhanced_scheduler.generate_dataset()
            
            # Override with current profiles
            self.enhanced_scheduler.dataset['pricing'][0] = np.array(pricing_profile) * 100  # Convert to cents
            self.enhanced_scheduler.dataset['renewable_generation'][0] = np.array(renewable_profile)
            
            # Run optimization
            result = self.enhanced_scheduler.optimize_schedule("dp")
            
            # Convert back to our format
            converted_schedule = {}
            for app_name, slots in result.schedule.items():
                if isinstance(slots, list) and slots:
                    # Convert hour-based to 15-min slots
                    converted_slots = []
                    for hour in slots:
                        converted_slots.extend([hour*4, hour*4+1, hour*4+2, hour*4+3])
                    converted_schedule[app_name] = converted_slots
            
            return {
                'schedule': converted_schedule,
                'failed_appliances': [],
                'enhanced_metrics': {
                    'par': result.par,
                    'comfort_score': result.comfort_score,
                    'algorithm': result.algorithm_used,
                    'execution_time': result.execution_time
                }
            }
            
        except Exception as e:
            logger.error(f"Enhanced DP failed: {e}")
            return self._schedule_mkp_only(pricing_profile, renewable_profile, existing_schedule)
    
    def _schedule_enhanced_ga(self, pricing_profile, renewable_profile, existing_schedule):
        """Enhanced Genetic Algorithm from notebook."""
        if not enhanced_available or not self.enhanced_scheduler:
            logger.warning("Enhanced GA not available, falling back to rule-based")
            return self._schedule_rule_based(pricing_profile, renewable_profile, existing_schedule)
        
        try:
            # Generate dataset compatible with enhanced scheduler
            self.enhanced_scheduler.generate_dataset()
            
            # Override with current profiles
            self.enhanced_scheduler.dataset['pricing'][0] = np.array(pricing_profile) * 100  # Convert to cents
            self.enhanced_scheduler.dataset['renewable_generation'][0] = np.array(renewable_profile)
            
            # Run optimization
            result = self.enhanced_scheduler.optimize_schedule("ga")
            
            # Convert back to our format
            converted_schedule = {}
            for app_name, slots in result.schedule.items():
                if isinstance(slots, list) and slots:
                    # Convert hour-based to 15-min slots
                    converted_slots = []
                    for hour in slots:
                        converted_slots.extend([hour*4, hour*4+1, hour*4+2, hour*4+3])
                    converted_schedule[app_name] = converted_slots
            
            return {
                'schedule': converted_schedule,
                'failed_appliances': [],
                'enhanced_metrics': {
                    'par': result.par,
                    'comfort_score': result.comfort_score,
                    'algorithm': result.algorithm_used,
                    'execution_time': result.execution_time
                }
            }
            
        except Exception as e:
            logger.error(f"Enhanced GA failed: {e}")
            return self._schedule_rule_based(pricing_profile, renewable_profile, existing_schedule)
    
    def _schedule_adaptive(self, pricing_profile, renewable_profile, existing_schedule):
        """Adaptive mode that selects best approach based on conditions."""
        # Analyze problem characteristics
        problem_complexity = self._analyze_problem_complexity(pricing_profile, renewable_profile)
        
        # Include enhanced algorithms in adaptive selection
        if enhanced_available and problem_complexity.get('complex_optimization', False):
            # Use enhanced algorithms for complex problems
            selected_mode = SchedulingMode.ENHANCED_GA
        elif problem_complexity['time_pressure'] and self.ml_model.model is not None:
            selected_mode = SchedulingMode.ML_ONLY
        elif problem_complexity['high_variability']:
            selected_mode = SchedulingMode.HYBRID_RULE_MKP
        elif problem_complexity['simple_case']:
            selected_mode = SchedulingMode.RULE_BASED
        else:
            # Use best performing mode from history
            selected_mode = self._get_best_performing_mode()
        
        logger.info(f"Adaptive mode selected: {selected_mode.value}")
        
        # Execute selected mode
        if selected_mode == SchedulingMode.RULE_BASED:
            return self._schedule_rule_based(pricing_profile, renewable_profile, existing_schedule)
        elif selected_mode == SchedulingMode.MKP_ONLY:
            return self._schedule_mkp_only(pricing_profile, renewable_profile, existing_schedule)
        elif selected_mode == SchedulingMode.ML_ONLY:
            return self._schedule_ml_only(pricing_profile, renewable_profile, existing_schedule)
        elif selected_mode == SchedulingMode.HYBRID_RULE_MKP:
            return self._schedule_hybrid_rule_mkp(pricing_profile, renewable_profile, existing_schedule)
        else:
            return self._schedule_hybrid_rule_ml(pricing_profile, renewable_profile, existing_schedule)
    
    def _select_adaptive_mode(self, pricing_profile, renewable_profile):
        """Select the best scheduling mode based on current conditions."""
        return SchedulingMode.ADAPTIVE
    
    def _analyze_problem_complexity(self, pricing_profile, renewable_profile):
        """Analyze problem characteristics to guide mode selection."""
        price_variance = np.var(pricing_profile)
        renewable_variance = np.var(renewable_profile)
        
        num_shiftable = len(self.appliance_manager.get_shiftable_appliances())
        
        return {
            'time_pressure': False,  # Could be set based on real-time constraints
            'high_variability': price_variance > 0.01 or renewable_variance > 0.5,
            'simple_case': num_shiftable <= 3 and price_variance < 0.005,
            'price_variance': price_variance,
            'renewable_variance': renewable_variance,
            'num_shiftable': num_shiftable
        }
    
    def _get_best_performing_mode(self):
        """Get the best performing mode from history."""
        if not any(perf['count'] > 0 for perf in self.mode_performance.values()):
            return SchedulingMode.HYBRID_RULE_MKP  # Default
        
        best_mode = min(
            self.mode_performance.items(),
            key=lambda x: x[1]['avg_cost'] if x[1]['count'] > 0 else float('inf')
        )[0]
        
        return best_mode
    
    def _calculate_existing_load(self, existing_schedule):
        """Calculate load profile from existing schedule."""
        load_per_slot = [0.0] * 96
        
        for app_name, slots in existing_schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                for slot in slots:
                    if 0 <= slot < 96:
                        load_per_slot[slot] += appliance.power_consumption
        
        return load_per_slot
    
    def _get_remaining_appliances(self, current_schedule):
        """Get appliances that still need scheduling."""
        scheduled_names = set(current_schedule.keys())
        return [
            app for app in self.appliance_manager.appliances
            if app.name not in scheduled_names
        ]
    
    def _calculate_load_profile(self, schedule):
        """Calculate load profile from schedule."""
        return self._calculate_existing_load(schedule)
    
    def _calculate_metrics(self, schedule, pricing_profile, renewable_profile, computation_time):
        """Calculate comprehensive metrics for the schedule."""
        load_profile = self._calculate_load_profile(schedule)
        
        # Basic metrics
        total_cost = self._calculate_total_cost(schedule, pricing_profile)
        peak_load = max(load_profile) if load_profile else 0
        avg_load = sum(load_profile) / len(load_profile) if load_profile else 0
        par = peak_load / avg_load if avg_load > 0 else float('inf')
        
        # Load factor (how evenly distributed)
        load_std = np.std(load_profile)
        load_factor = 1.0 / (1.0 + load_std / max(avg_load, 1))
        
        # Renewable utilization
        total_renewable = sum(renewable_profile)
        total_consumption = sum(load_profile) / 1000  # Convert to kW
        renewable_utilization = min(total_renewable, total_consumption) / max(total_consumption, 0.1)
        
        # User comfort (preference satisfaction)
        comfort_score = self._calculate_comfort_score(schedule)
        
        # Success rate
        total_appliances = len(self.appliance_manager.appliances)
        scheduled_appliances = len(schedule)
        success_rate = scheduled_appliances / total_appliances if total_appliances > 0 else 0
        
        # Cost savings (compared to baseline)
        baseline_cost = self._calculate_baseline_cost(pricing_profile)
        cost_savings_percent = max(0, (baseline_cost - total_cost) / baseline_cost * 100) if baseline_cost > 0 else 0
        
        return SchedulingMetrics(
            total_cost=total_cost,
            peak_load=peak_load,
            peak_to_average_ratio=par,
            load_factor=load_factor,
            renewable_utilization=renewable_utilization,
            user_comfort_score=comfort_score,
            computation_time=computation_time,
            success_rate=success_rate,
            cost_savings_percent=cost_savings_percent
        )
    
    def _calculate_total_cost(self, schedule, pricing_profile):
        """Calculate total electricity cost."""
        total_cost = 0.0
        
        for app_name, slots in schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                for slot in slots:
                    if 0 <= slot < 96:
                        energy_kwh = (appliance.power_consumption * 0.25) / 1000
                        cost = energy_kwh * pricing_profile[slot]
                        total_cost += cost
        
        return total_cost
    
    def _calculate_comfort_score(self, schedule):
        """Calculate user comfort score based on preference satisfaction."""
        total_score = 0.0
        total_appliances = 0
        
        for app_name, slots in schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance and appliance.user_preferred_slots:
                total_appliances += 1
                
                # Calculate overlap with preferred slots
                overlap = len(set(slots) & set(appliance.user_preferred_slots))
                score = overlap / len(slots) if slots else 0
                total_score += score
        
        return total_score / total_appliances if total_appliances > 0 else 1.0
    
    def _calculate_baseline_cost(self, pricing_profile):
        """Calculate baseline cost with naive scheduling."""
        # Simple baseline: schedule all appliances at their earliest start time
        baseline_cost = 0.0
        
        for appliance in self.appliance_manager.appliances:
            start_slot = appliance.earliest_start
            for i in range(appliance.duration):
                slot = start_slot + i
                if slot < 96:
                    energy_kwh = (appliance.power_consumption * 0.25) / 1000
                    baseline_cost += energy_kwh * pricing_profile[slot]
        
        return baseline_cost
    
    def _update_performance_history(self, result):
        """Update performance tracking for adaptive mode."""
        mode = result.mode_used
        if mode in self.mode_performance:
            perf = self.mode_performance[mode]
            
            # Update running averages
            count = perf['count']
            perf['avg_cost'] = (perf['avg_cost'] * count + result.metrics.total_cost) / (count + 1)
            perf['avg_time'] = (perf['avg_time'] * count + result.metrics.computation_time) / (count + 1)
            perf['count'] = count + 1
        
        # Keep recent history
        self.performance_history.append({
            'timestamp': result.timestamp,
            'mode': mode.value,
            'cost': result.metrics.total_cost,
            'par': result.metrics.peak_to_average_ratio,
            'time': result.metrics.computation_time
        })
        
        # Limit history size
        if len(self.performance_history) > 100:
            self.performance_history = self.performance_history[-100:]
    
    def _create_fallback_schedule(self, pricing_profile, renewable_profile, existing_schedule):
        """Create a safe fallback schedule when main scheduling fails."""
        logger.warning("Creating fallback schedule")
        
        try:
            # Try simple rule-based scheduling
            result = self.rule_scheduler.schedule_appliances(
                pricing_profile, renewable_profile, existing_schedule
            )
            
            computation_time = 0.001  # Minimal time
            metrics = self._calculate_metrics(
                result.appliance_schedules, pricing_profile, renewable_profile, computation_time
            )
            
            return SchedulingResult(
                schedule=result.appliance_schedules,
                metrics=metrics,
                mode_used=SchedulingMode.RULE_BASED,
                failed_appliances=result.failed_schedules,
                load_profile=self._calculate_load_profile(result.appliance_schedules),
                timestamp=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Fallback scheduling also failed: {str(e)}")
            
            # Ultimate fallback: empty schedule
            empty_metrics = SchedulingMetrics(
                total_cost=0.0, peak_load=0.0, peak_to_average_ratio=0.0,
                load_factor=0.0, renewable_utilization=0.0, user_comfort_score=0.0,
                computation_time=0.001, success_rate=0.0, cost_savings_percent=0.0
            )
            
            return SchedulingResult(
                schedule={},
                metrics=empty_metrics,
                mode_used=SchedulingMode.RULE_BASED,
                failed_appliances=[app.name for app in self.appliance_manager.appliances],
                load_profile=[0.0] * 96,
                timestamp=datetime.now()
            )
    
    def load_ml_model(self, model_path: str):
        """Load a trained ML model."""
        try:
            self.ml_model.load_model(model_path)
            self.ml_model_path = model_path
            logger.info(f"ML model loaded from {model_path}")
        except Exception as e:
            logger.error(f"Failed to load ML model: {str(e)}")
    
    def get_performance_summary(self):
        """Get performance summary for all modes."""
        return {
            'mode_performance': self.mode_performance,
            'recent_history': self.performance_history[-10:] if self.performance_history else [],
            'total_schedules': len(self.performance_history)
        }

# Sample usage and testing
if __name__ == "__main__":
    # Create test environment
    manager = ApplianceManager()
    scheduler = SmartEnergyScheduler(manager)
    
    print("Smart Energy Scheduler Integration Test")
    print("=" * 60)
    
    # Create test data
    pricing = create_sample_pricing_profile()
    renewable = create_sample_renewable_profile()
    
    # Test different modes
    modes_to_test = [
        SchedulingMode.RULE_BASED,
        SchedulingMode.MKP_ONLY,
        SchedulingMode.HYBRID_RULE_MKP,
        SchedulingMode.ADAPTIVE
    ]
    
    results = {}
    
    for mode in modes_to_test:
        print(f"\nTesting {mode.value}:")
        print("-" * 40)
        
        result = scheduler.schedule_appliances(pricing, renewable, mode)
        results[mode.value] = result
        
        print(f"  Scheduled appliances: {len(result.schedule)}")
        print(f"  Total cost: ${result.metrics.total_cost:.2f}")
        print(f"  Peak load: {result.metrics.peak_load:.0f}W")
        print(f"  PAR: {result.metrics.peak_to_average_ratio:.2f}")
        print(f"  Computation time: {result.metrics.computation_time:.3f}s")
        print(f"  Success rate: {result.metrics.success_rate:.1%}")
        print(f"  Cost savings: {result.metrics.cost_savings_percent:.1f}%")
        
        if result.failed_appliances:
            print(f"  Failed: {', '.join(result.failed_appliances)}")
    
    # Find best result
    best_mode = min(results.keys(), key=lambda k: results[k].metrics.total_cost)
    print(f"\nBest performing mode: {best_mode}")
    print(f"Cost: ${results[best_mode].metrics.total_cost:.2f}")
    
    # Performance summary
    print(f"\nPerformance Summary:")
    summary = scheduler.get_performance_summary()
    for mode, perf in summary['mode_performance'].items():
        if perf['count'] > 0:
            print(f"  {mode.value}: avg_cost=${perf['avg_cost']:.2f}, avg_time={perf['avg_time']:.3f}s")