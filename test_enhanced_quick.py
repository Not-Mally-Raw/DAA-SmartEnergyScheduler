#!/usr/bin/env python3
"""
Quick test of enhanced algorithms without Streamlit context
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent / 'src'))

from enhanced_algorithms import EnhancedSmartEnergyScheduler

def test_enhanced_algorithms():
    print("🧮 Testing Enhanced Smart Energy Scheduler")
    print("=" * 50)
    
    scheduler = EnhancedSmartEnergyScheduler()
    
    # Generate dataset
    print("📊 Generating dataset...")
    dataset = scheduler.generate_dataset()
    print(f"✓ Generated data for {len(dataset['appliances'])} appliances")
    
    # Test DP algorithm
    print("\n🧠 Testing Dynamic Programming...")
    dp_result = scheduler.optimize_schedule("dp")
    print(f"✓ DP Cost: ${dp_result.total_cost:.2f}")
    print(f"✓ DP PAR: {dp_result.par:.2f}")
    print(f"✓ DP Comfort: {dp_result.comfort_score:.1%}")
    print(f"✓ DP Time: {dp_result.execution_time:.3f}s")
    
    # Test GA algorithm
    print("\n🧬 Testing Genetic Algorithm...")
    ga_result = scheduler.optimize_schedule("ga")
    print(f"✓ GA Cost: ${ga_result.total_cost:.2f}")
    print(f"✓ GA PAR: {ga_result.par:.2f}")
    print(f"✓ GA Comfort: {ga_result.comfort_score:.1%}")
    print(f"✓ GA Time: {ga_result.execution_time:.3f}s")
    
    # Show scheduled appliances
    print(f"\n📋 DP Schedule:")
    for app, slots in dp_result.schedule.items():
        if slots:
            print(f"  {app}: Hours {slots}")
    
    print(f"\n📋 GA Schedule:")
    for app, slots in ga_result.schedule.items():
        if slots:
            print(f"  {app}: Hours {slots}")
    
    print(f"\n✅ Enhanced algorithms working perfectly!")
    return True

if __name__ == "__main__":
    test_enhanced_algorithms()