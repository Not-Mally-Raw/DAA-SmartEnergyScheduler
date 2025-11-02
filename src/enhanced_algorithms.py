"""
Advanced Smart Energy Scheduling Algorithms
Integrated from DaaPBL1.ipynb notebook

Features:
1. Multi-dimensional Knapsack Problem (MKP) with Dynamic Programming
2. Genetic Algorithm optimization for complex constraints
3. Rule-based intelligent scheduling
4. TOU pricing optimization
5. PAR (Peak-to-Average Ratio) minimization
6. User comfort optimization
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import json
from datetime import datetime
import copy
import random

class PriceLevel(Enum):
    """Electricity price levels"""
    OFF_PEAK = "off_peak"
    MID_PEAK = "mid_peak" 
    PEAK = "peak"
    CRITICAL_PEAK = "critical_peak"

class AppliancePriority(Enum):
    """Appliance priority levels"""
    CRITICAL = 10  # Must run (refrigerator, medical equipment)
    HIGH = 8       # Important (EV charging, water heater)
    MEDIUM = 6     # Moderate (washing machine, dishwasher)
    LOW = 4        # Deferrable (pool pump, irrigation)

@dataclass
class OptimizationResult:
    """Container for optimization results"""
    schedule: Dict[str, List[int]]
    load_profile: np.ndarray
    total_cost: float
    par: float
    comfort_score: float
    peak_load: float
    algorithm_used: str
    execution_time: float

class SmartEnergyDatasetGenerator:
    """Enhanced dataset generator for realistic energy scheduling scenarios"""
    
    def __init__(self, seed=42):
        np.random.seed(seed)
        self.time_slots = 24  # 24 hours
        self.days = 7  # 1 week of data

    def generate_tou_pricing(self):
        """Generate Time-of-Use pricing with realistic patterns"""
        pricing_structure = {
            'off_peak': 8.5,      # 11 PM - 7 AM
            'mid_peak': 13.2,     # 7 AM - 11 AM, 5 PM - 11 PM
            'peak': 18.7          # 11 AM - 5 PM
        }

        pricing_schedule = []
        for day in range(self.days):
            day_prices = []
            for hour in range(self.time_slots):
                # Time-based pricing
                if 23 <= hour or hour < 7:
                    base_price = pricing_structure['off_peak']
                elif (7 <= hour < 11) or (17 <= hour < 23):
                    base_price = pricing_structure['mid_peak']
                else:
                    base_price = pricing_structure['peak']

                # Add realistic variations
                price = base_price * (1 + np.random.uniform(-0.05, 0.05))
                
                # Occasional critical peak pricing events
                if 11 <= hour < 17 and np.random.random() < 0.05:
                    price *= 2.5  # CPP spike

                day_prices.append(round(price, 2))
            pricing_schedule.append(day_prices)

        return np.array(pricing_schedule)

    def generate_enhanced_appliances(self):
        """Generate comprehensive appliance database"""
        appliances = {
            # Fixed appliances (always on or fixed schedule)
            'FRIDGE': {
                'category': 'fixed', 
                'power_rating': 0.15, 
                'duration': 24,
                'priority': AppliancePriority.CRITICAL.value, 
                'fixed_hours': list(range(24)), 
                'interruptible': False, 
                'comfort_weight': 1.0,
                'pin': 2
            },
            'WIFI_ROUTER': {
                'category': 'fixed', 
                'power_rating': 0.02, 
                'duration': 24,
                'priority': AppliancePriority.CRITICAL.value, 
                'fixed_hours': list(range(24)), 
                'interruptible': False, 
                'comfort_weight': 1.0,
                'pin': None
            },
            'LIGHT': {
                'category': 'fixed', 
                'power_rating': 0.06, 
                'duration': 6,
                'priority': AppliancePriority.HIGH.value, 
                'fixed_hours': [6, 7, 8, 18, 19, 20], 
                'interruptible': False, 
                'comfort_weight': 0.9,
                'pin': 21
            },

            # Shiftable appliances (flexible timing)
            'WASHING_MACHINE': {
                'category': 'shiftable', 
                'power_rating': 0.8, 
                'duration': 2,
                'priority': AppliancePriority.MEDIUM.value, 
                'earliest_start': 6, 
                'latest_start': 20,
                'interruptible': False, 
                'comfort_weight': 0.7, 
                'energy_consumption': 1.6,
                'pin': 5
            },
            'TV': {
                'category': 'shiftable', 
                'power_rating': 0.12, 
                'duration': 4,
                'priority': AppliancePriority.MEDIUM.value, 
                'earliest_start': 17, 
                'latest_start': 22,
                'interruptible': False, 
                'comfort_weight': 0.8, 
                'energy_consumption': 0.48,
                'pin': 4
            },
            'MOBILE_CHARGER': {
                'category': 'shiftable', 
                'power_rating': 0.025, 
                'duration': 3,
                'priority': AppliancePriority.HIGH.value, 
                'earliest_start': 0, 
                'latest_start': 6,
                'interruptible': True, 
                'comfort_weight': 0.6, 
                'energy_consumption': 0.075,
                'pin': 19
            },

            # Interruptible appliances (can be paused)
            'FAN': {
                'category': 'interruptible', 
                'power_rating': 0.075, 
                'duration': 8,
                'priority': AppliancePriority.MEDIUM.value, 
                'earliest_start': 10, 
                'latest_start': 22,
                'interruptible': True, 
                'comfort_weight': 0.7, 
                'min_continuous_hours': 1, 
                'energy_consumption': 0.6,
                'pin': 18
            }
        }

        return appliances

    def generate_renewable_energy(self):
        """Generate realistic solar PV generation profile"""
        renewable_gen = []
        for _ in range(self.days):
            day_gen = []
            peak_capacity = np.random.uniform(2.0, 3.0)  # Adjusted for home scale
            for hour in range(self.time_slots):
                if 6 <= hour <= 18:
                    # Solar generation curve
                    normalized_hour = (hour - 6) / 12
                    solar_factor = np.sin(normalized_hour * np.pi)
                    cloud_factor = np.random.uniform(0.7, 1.0)
                    generation = peak_capacity * solar_factor * cloud_factor
                else:
                    generation = 0.0
                day_gen.append(round(generation, 3))
            renewable_gen.append(day_gen)
        return np.array(renewable_gen)

class MultiDimensionalKnapsackScheduler:
    """Advanced MKP solver with multiple optimization algorithms"""
    
    def __init__(self, appliances: Dict, pricing: np.ndarray, renewable: np.ndarray, user_prefs: Dict):
        self.appliances = appliances
        self.pricing = pricing
        self.renewable = renewable
        self.user_prefs = user_prefs
        self.time_slots = len(pricing)
        
        # Optimization parameters
        self.max_power = user_prefs.get('max_total_power', 5.0)  # kW
        self.cost_weight = user_prefs.get('cost_weight', 0.7)
        self.comfort_weight = user_prefs.get('comfort_weight', 0.3)
        self.par_penalty = user_prefs.get('par_penalty', 0.5)

    def calculate_net_load(self, gross_load: np.ndarray) -> np.ndarray:
        """Calculate net load after renewable generation"""
        return np.maximum(0, gross_load - self.renewable)

    def calculate_par(self, load_profile: np.ndarray) -> float:
        """Calculate Peak-to-Average Ratio"""
        avg_load = np.mean(load_profile)
        if avg_load == 0:
            return 0
        return np.max(load_profile) / avg_load

    def calculate_cost(self, load_profile: np.ndarray) -> float:
        """Calculate total electricity cost"""
        net_load = self.calculate_net_load(load_profile)
        cost = np.sum(net_load * self.pricing) / 100  # Convert cents to dollars
        return cost

    def calculate_comfort_score(self, schedule: Dict) -> float:
        """Calculate user comfort based on preferences"""
        total_weight = 0
        achieved_weight = 0

        for app_name, slots in schedule.items():
            if app_name not in self.appliances:
                continue

            app = self.appliances[app_name]
            comfort_w = app['comfort_weight']
            priority = app['priority']

            total_weight += comfort_w * priority

            # Check scheduling preferences
            if app['category'] == 'shiftable':
                earliest = app['earliest_start']
                latest = app['latest_start']
                scheduled_in_window = any(earliest <= slot <= latest for slot in slots)
                if scheduled_in_window:
                    achieved_weight += comfort_w * priority
            else:
                achieved_weight += comfort_w * priority

        return achieved_weight / total_weight if total_weight > 0 else 0

    def dynamic_programming_solve(self) -> OptimizationResult:
        """Solve using Dynamic Programming approach"""
        import time
        start_time = time.time()
        
        # Separate appliances by category
        shiftable_apps = {name: app for name, app in self.appliances.items()
                          if app['category'] == 'shiftable'}

        # Initialize with fixed appliances
        load_profile = np.zeros(self.time_slots)
        schedule = {}

        # Schedule fixed appliances first
        for app_name, app in self.appliances.items():
            if app['category'] == 'fixed':
                schedule[app_name] = app['fixed_hours']
                for hour in app['fixed_hours']:
                    if hour < self.time_slots:
                        load_profile[hour] += app['power_rating']

        # Optimize shiftable appliances using DP
        shiftable_list = list(shiftable_apps.items())
        shiftable_list.sort(key=lambda x: x[1]['priority'], reverse=True)

        for app_name, app in shiftable_list:
            best_cost = float('inf')
            best_schedule = None

            earliest = app['earliest_start']
            latest = app['latest_start']
            duration = int(app['duration'])
            power = app['power_rating']

            # Try all possible start times
            for start in range(earliest, min(latest + 1, self.time_slots - duration + 1)):
                temp_load = load_profile.copy()
                slots = list(range(start, start + duration))

                # Check power constraint
                feasible = True
                for slot in slots:
                    temp_load[slot] += power
                    if temp_load[slot] > self.max_power:
                        feasible = False
                        break

                if not feasible:
                    continue

                # Calculate objective
                net_load = self.calculate_net_load(temp_load)
                cost = self.calculate_cost(temp_load)
                par = self.calculate_par(net_load)
                objective = cost + self.par_penalty * par

                if objective < best_cost:
                    best_cost = objective
                    best_schedule = slots

            if best_schedule is not None:
                schedule[app_name] = best_schedule
                for slot in best_schedule:
                    load_profile[slot] += power

        # Calculate final metrics
        net_load = self.calculate_net_load(load_profile)
        total_cost = self.calculate_cost(load_profile)
        par = self.calculate_par(net_load)
        comfort_score = self.calculate_comfort_score(schedule)
        peak_load = np.max(load_profile)
        
        execution_time = time.time() - start_time

        return OptimizationResult(
            schedule=schedule,
            load_profile=load_profile,
            total_cost=total_cost,
            par=par,
            comfort_score=comfort_score,
            peak_load=peak_load,
            algorithm_used="Dynamic Programming",
            execution_time=execution_time
        )

    def genetic_algorithm_solve(self, population_size=30, generations=50) -> OptimizationResult:
        """Solve using Genetic Algorithm"""
        import time
        start_time = time.time()
        
        shiftable_apps = {name: app for name, app in self.appliances.items()
                          if app['category'] == 'shiftable'}

        if not shiftable_apps:
            return self.dynamic_programming_solve()

        # Initialize base load with fixed appliances
        base_load = np.zeros(self.time_slots)
        fixed_schedule = {}
        
        for app_name, app in self.appliances.items():
            if app['category'] == 'fixed':
                fixed_schedule[app_name] = app['fixed_hours']
                for hour in app['fixed_hours']:
                    if hour < self.time_slots:
                        base_load[hour] += app['power_rating']

        app_names = list(shiftable_apps.keys())

        def create_chromosome():
            """Create random valid chromosome"""
            chromosome = {}
            for app_name in app_names:
                app = shiftable_apps[app_name]
                earliest = app['earliest_start']
                latest = app['latest_start']
                duration = int(app['duration'])
                max_start = min(latest, self.time_slots - duration)
                if max_start >= earliest:
                    start = np.random.randint(earliest, max_start + 1)
                    chromosome[app_name] = start
                else:
                    chromosome[app_name] = earliest
            return chromosome

        def fitness(chromosome):
            """Calculate fitness (lower is better)"""
            load = base_load.copy()
            penalty = 0

            for app_name, start in chromosome.items():
                app = shiftable_apps[app_name]
                duration = int(app['duration'])
                power = app['power_rating']

                for slot in range(start, start + duration):
                    if slot >= self.time_slots:
                        penalty += 1000
                        continue
                    load[slot] += power
                    if load[slot] > self.max_power:
                        penalty += (load[slot] - self.max_power) * 100

            net_load = self.calculate_net_load(load)
            cost = self.calculate_cost(load)
            par = self.calculate_par(net_load)
            
            return cost + self.par_penalty * par + penalty

        def crossover(parent1, parent2):
            """Single-point crossover"""
            child = {}
            for app_name in app_names:
                if random.random() < 0.5:
                    child[app_name] = parent1[app_name]
                else:
                    child[app_name] = parent2[app_name]
            return child

        def mutate(chromosome, mutation_rate=0.1):
            """Random mutation"""
            for app_name in app_names:
                if random.random() < mutation_rate:
                    app = shiftable_apps[app_name]
                    earliest = app['earliest_start']
                    latest = app['latest_start']
                    duration = int(app['duration'])
                    max_start = min(latest, self.time_slots - duration)
                    if max_start >= earliest:
                        chromosome[app_name] = np.random.randint(earliest, max_start + 1)
            return chromosome

        # Initialize population
        population = [create_chromosome() for _ in range(population_size)]

        # Evolution
        for generation in range(generations):
            # Evaluate fitness
            fitness_scores = [(fitness(chrom), chrom) for chrom in population]
            fitness_scores.sort(key=lambda x: x[0])

            # Selection (top 50%)
            selected = [chrom for _, chrom in fitness_scores[:population_size//2]]

            # Create new generation
            new_population = selected.copy()
            
            while len(new_population) < population_size:
                parent1 = random.choice(selected)
                parent2 = random.choice(selected)
                child = crossover(parent1, parent2)
                child = mutate(child)
                new_population.append(child)

            population = new_population

        # Get best solution
        best_chromosome = min(population, key=fitness)
        
        # Build final schedule
        final_schedule = fixed_schedule.copy()
        load_profile = base_load.copy()
        
        for app_name, start in best_chromosome.items():
            app = shiftable_apps[app_name]
            duration = int(app['duration'])
            power = app['power_rating']
            slots = list(range(start, start + duration))
            final_schedule[app_name] = slots
            
            for slot in slots:
                if slot < self.time_slots:
                    load_profile[slot] += power

        # Calculate metrics
        net_load = self.calculate_net_load(load_profile)
        total_cost = self.calculate_cost(load_profile)
        par = self.calculate_par(net_load)
        comfort_score = self.calculate_comfort_score(final_schedule)
        peak_load = np.max(load_profile)
        
        execution_time = time.time() - start_time

        return OptimizationResult(
            schedule=final_schedule,
            load_profile=load_profile,
            total_cost=total_cost,
            par=par,
            comfort_score=comfort_score,
            peak_load=peak_load,
            algorithm_used="Genetic Algorithm",
            execution_time=execution_time
        )

class EnhancedSmartEnergyScheduler:
    """Enhanced scheduler with multiple algorithms from notebook"""
    
    def __init__(self):
        self.data_generator = SmartEnergyDatasetGenerator()
        self.dataset = None
        self.results = {}

    def generate_dataset(self):
        """Generate comprehensive dataset"""
        self.dataset = {
            'pricing': self.data_generator.generate_tou_pricing(),
            'appliances': self.data_generator.generate_enhanced_appliances(),
            'renewable_generation': self.data_generator.generate_renewable_energy(),
            'user_preferences': {
                'max_total_power': 5.0,  # kW
                'comfort_threshold': 0.6,
                'cost_weight': 0.7,
                'comfort_weight': 0.3,
                'par_penalty': 0.5
            }
        }
        return self.dataset

    def optimize_schedule(self, algorithm="auto") -> OptimizationResult:
        """Optimize schedule using specified algorithm"""
        if not self.dataset:
            self.generate_dataset()

        # Use first day for optimization
        pricing = self.dataset['pricing'][0]
        renewable = self.dataset['renewable_generation'][0]
        appliances = self.dataset['appliances']
        user_prefs = self.dataset['user_preferences']

        scheduler = MultiDimensionalKnapsackScheduler(
            appliances, pricing, renewable, user_prefs
        )

        if algorithm == "dynamic_programming" or algorithm == "dp":
            result = scheduler.dynamic_programming_solve()
        elif algorithm == "genetic_algorithm" or algorithm == "ga":
            result = scheduler.genetic_algorithm_solve()
        elif algorithm == "auto":
            # Choose algorithm based on problem size
            shiftable_count = sum(1 for app in appliances.values() 
                                if app['category'] == 'shiftable')
            if shiftable_count <= 4:
                result = scheduler.dynamic_programming_solve()
            else:
                result = scheduler.genetic_algorithm_solve()
        else:
            raise ValueError(f"Unknown algorithm: {algorithm}")

        self.results[algorithm] = result
        return result

    def get_appliance_for_hardware(self, appliance_name: str) -> Optional[Dict]:
        """Get appliance config compatible with hardware interface"""
        if not self.dataset:
            return None
            
        appliances = self.dataset['appliances']
        if appliance_name in appliances:
            app = appliances[appliance_name].copy()
            # Convert power from kW to W for hardware interface
            app['power_consumption'] = app['power_rating'] * 1000
            app['name'] = appliance_name
            app['duration_hours'] = app['duration']
            return app
        return None

    def compare_algorithms(self) -> Dict:
        """Compare all available algorithms"""
        dp_result = self.optimize_schedule("dp")
        ga_result = self.optimize_schedule("ga")
        
        comparison = {
            "Dynamic Programming": {
                "cost": dp_result.total_cost,
                "par": dp_result.par,
                "comfort": dp_result.comfort_score,
                "peak_load": dp_result.peak_load,
                "execution_time": dp_result.execution_time
            },
            "Genetic Algorithm": {
                "cost": ga_result.total_cost,
                "par": ga_result.par,
                "comfort": ga_result.comfort_score,
                "peak_load": ga_result.peak_load,
                "execution_time": ga_result.execution_time
            }
        }
        
        return comparison

# Example usage
if __name__ == "__main__":
    # Demo the enhanced scheduler
    print("🚀 Enhanced Smart Energy Scheduler Demo")
    print("=" * 50)
    
    scheduler = EnhancedSmartEnergyScheduler()
    
    # Generate dataset
    print("📊 Generating realistic dataset...")
    dataset = scheduler.generate_dataset()
    print(f"✓ Generated data for {len(dataset['appliances'])} appliances")
    
    # Compare algorithms
    print("\n🧮 Comparing optimization algorithms...")
    comparison = scheduler.compare_algorithms()
    
    print(f"\n{'Algorithm':<20} {'Cost ($)':<10} {'PAR':<8} {'Comfort':<10} {'Time (s)':<10}")
    print("-" * 60)
    for algo, metrics in comparison.items():
        print(f"{algo:<20} {metrics['cost']:<10.2f} {metrics['par']:<8.2f} "
              f"{metrics['comfort']:<10.1%} {metrics['execution_time']:<10.3f}")
    
    print("\n✅ Enhanced algorithms ready for integration!")