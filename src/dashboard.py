"""
Interactive Streamlit Dashboard for Smart Energy Scheduler
Real-time monitoring and visualization of energy scheduling system.
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import time
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import threading
import queue
import platform
import shutil

try:
    import psutil
except Exception:
    psutil = None

# Import hardware interface
try:
    from hardware_interface import HardwareInterface
    hardware_available = True
except ImportError:
    hardware_available = False
    print("Warning: Hardware interface not available")

# GPIO and SSH imports with robust fallback (kept for compatibility)
gpio_available = False
ssh_available = False
gpiozero = None
PWMLED = None
paramiko = None

try:
    import gpiozero
    from gpiozero import PWMLED, Device
    gpio_available = True
except ImportError:
    # Create mock GPIO classes for development
    class MockPWMLED:
        def __init__(self, pin, initial_value=0):
            self.pin = pin
            self.value = initial_value
            print(f"Mock GPIO: Initialized PWM on pin {pin} with value {initial_value}")
        def close(self):
            print(f"Mock GPIO: Closed PWM on pin {self.pin}")
    PWMLED = MockPWMLED
    
    class MockDevice:
        pass
    Device = MockDevice
    
    gpio_available = False  # Set to False to use mock classes
    
try:
    import paramiko
    ssh_available = True
except ImportError:
    # Create mock SSH client for development
    class MockSSHClient:
        def connect(self, *args, **kwargs):
            raise Exception("SSH not available - install paramiko")
        def exec_command(self, cmd):
            return None, None, None
        def close(self):
            pass
        def set_missing_host_key_policy(self, policy):
            pass
    paramiko = type('module', (), {'SSHClient': MockSSHClient, 'AutoAddPolicy': lambda: None, 'AuthenticationException': Exception})()

from appliances import ApplianceManager, slot_to_time_string
from scheduler import SmartEnergyScheduler, SchedulingMode, SchedulingResult
from rule_based import create_sample_pricing_profile, create_sample_renewable_profile
from main import SmartHomeSimulator, SimulationConfig

# Configure Streamlit page
st.set_page_config(
    page_title="Smart Energy Scheduler Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .metric-container {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 10px;
        border-left: 4px solid #1f77b4;
    }
    .appliance-on {
        background-color: #d4edda;
        color: #155724;
        padding: 0.25rem 0.5rem;
        border-radius: 5px;
        margin: 0.25rem;
    }
    .appliance-off {
        background-color: #f8d7da;
        color: #721c24;
        padding: 0.25rem 0.5rem;
        border-radius: 5px;
        margin: 0.25rem;
    }
    .cost-savings {
        font-size: 1.2rem;
        font-weight: bold;
        color: #28a745;
    }
</style>
""", unsafe_allow_html=True)

class DashboardState:
    """Manages dashboard state and data."""
    
    def __init__(self):
        self.appliance_manager = ApplianceManager()
        self.scheduler = SmartEnergyScheduler(self.appliance_manager)
        
        # Initialize session state
        if 'simulation_running' not in st.session_state:
            st.session_state.simulation_running = False
        
        if 'current_schedule' not in st.session_state:
            st.session_state.current_schedule = {}
        
        if 'metrics_history' not in st.session_state:
            st.session_state.metrics_history = []
        
        if 'current_slot' not in st.session_state:
            st.session_state.current_slot = 0
        
        if 'pricing_profile' not in st.session_state:
            st.session_state.pricing_profile = create_sample_pricing_profile()
        
        if 'renewable_profile' not in st.session_state:
            st.session_state.renewable_profile = create_sample_renewable_profile()

        # PWM / Duty-cycle per appliance (0-100)
        if 'appliance_pwm' not in st.session_state:
            st.session_state.appliance_pwm = {app.name: 100 for app in self.appliance_manager.appliances}

        # Battery model
        if 'battery_soc' not in st.session_state:
            st.session_state.battery_soc = 0.5  # 50% SOC default
        if 'battery_power' not in st.session_state:
            st.session_state.battery_power = 0.0  # kW, positive = discharge

        # Raspberry Pi integration mode: 'simulated', 'local', 'remote'
        if 'pi_mode' not in st.session_state:
            st.session_state.pi_mode = 'simulated'
        if 'pi_remote_host' not in st.session_state:
            st.session_state.pi_remote_host = ''
        
        # GPIO PWM objects (for real Pi hardware - legacy)
        if 'gpio_pwm_objects' not in st.session_state:
            st.session_state.gpio_pwm_objects = {}
        if 'gpio_enabled' not in st.session_state:
            st.session_state.gpio_enabled = False
        
        # Hardware interface (new)
        if 'hardware_enabled' not in st.session_state:
            st.session_state.hardware_enabled = False
        if 'hardware_connected' not in st.session_state:
            st.session_state.hardware_connected = False
        if 'hardware_status' not in st.session_state:
            st.session_state.hardware_status = {}
        if 'hardware_sensors' not in st.session_state:
            st.session_state.hardware_sensors = {}
        if 'hardware_appliances' not in st.session_state:
            st.session_state.hardware_appliances = {}
        
        # Simulation cycle control
        if 'simulation_running' not in st.session_state:
            st.session_state.simulation_running = False
        if 'simulation_speed' not in st.session_state:
            st.session_state.simulation_speed = 1  # 1x speed
        if 'last_simulation_time' not in st.session_state:
            st.session_state.last_simulation_time = time.time()
        if 'power_consumption_history' not in st.session_state:
            st.session_state.power_consumption_history = []
        if 'cost_history' not in st.session_state:
            st.session_state.cost_history = []
        if 'renewable_history' not in st.session_state:
            st.session_state.renewable_history = []
        if 'simulation_data' not in st.session_state:
            st.session_state.simulation_data = {
                'timestamps': [],
                'total_power': [],
                'renewable_power': [],
                'grid_power': [],
                'costs': [],
                'active_appliances': []
            }

def main():
    """Main dashboard function."""
    
    dashboard_state = DashboardState()
    
    # Title and header
    st.title("⚡ Smart Energy Scheduler Dashboard")
    st.markdown("Real-time IoT energy optimization with ML and optimization algorithms")
    
    # Sidebar controls
    with st.sidebar:
        st.header("🎛️ Control Panel")
        
        # Scheduling mode selection
        mode = st.selectbox(
            "Scheduling Algorithm",
            options=[
                "Adaptive (Recommended)",
                "Rule-Based",
                "MKP Optimization",
                "ML Prediction",
                "Hybrid Rule+MKP",
                "Hybrid Rule+ML",
                "🧠 Enhanced DP (from Notebook)",
                "🧬 Enhanced GA (from Notebook)"
            ],
            index=0
        )
        
        # Map selection to enum
        mode_mapping = {
            "Adaptive (Recommended)": SchedulingMode.ADAPTIVE,
            "Rule-Based": SchedulingMode.RULE_BASED,
            "MKP Optimization": SchedulingMode.MKP_ONLY,
            "ML Prediction": SchedulingMode.ML_ONLY,
            "Hybrid Rule+MKP": SchedulingMode.HYBRID_RULE_MKP,
            "Hybrid Rule+ML": SchedulingMode.HYBRID_RULE_ML,
            "🧠 Enhanced DP (from Notebook)": SchedulingMode.ENHANCED_DP,
            "🧬 Enhanced GA (from Notebook)": SchedulingMode.ENHANCED_GA
        }
        selected_mode = mode_mapping[mode]
        
        st.divider()
        # Raspberry Pi integration
        st.subheader("🖥️ Raspberry Pi / Device")
        pi_mode = st.radio(
            "Pi Mode",
            options=["simulated", "local", "remote"],
            index=["simulated", "local", "remote"].index(st.session_state.pi_mode)
        )
        st.session_state.pi_mode = pi_mode

        if pi_mode == 'remote':
            st.text_input("Remote Host (IP or hostname)", key='pi_remote_host')
            st.text_input("SSH Username", key='pi_ssh_user')
            st.text_input("SSH Password (optional)", key='pi_ssh_pass', type='password')
            st.markdown("Tip: Remote integration uses SSH polling (optional).")
        
        # Hardware Controls (ESP32/Wokwi/PlatformIO)
        if pi_mode in ['local', 'simulated']:
            st.write("**Hardware Interface:**")
            hardware_enable = st.checkbox("Enable Hardware Control", value=st.session_state.get('hardware_enabled', False))
            st.session_state.hardware_enabled = hardware_enable
            
            if hardware_enable:
                if hardware_available:
                    st.success("✅ Hardware interface available")
                    
                    # Initialize hardware button
                    if not st.session_state.get('hardware_connected', False):
                        if st.button("🔧 Connect Hardware"):
                            initialize_hardware()
                    else:
                        hw_mode = getattr(st.session_state.get('hardware_interface'), 'mode', 'unknown')
                        st.success(f"🔌 Hardware connected via {hw_mode.upper()}")
                        
                        # Connection status
                        if 'hardware_status' in st.session_state:
                            status = st.session_state.hardware_status
                            if status.get('systemActive', False):
                                st.info(f"⚡ System active - {status.get('totalPower', 0):.1f}W")
                            else:
                                st.info("💤 System idle")
                        
                        # Emergency stop button
                        if st.button("🛑 Emergency Stop", type="secondary"):
                            if hasattr(st.session_state, 'hardware_interface'):
                                st.session_state.hardware_interface.reset_all_appliances()
                            st.warning("⚠️ All appliances stopped!")
                        
                        # Hardware test controls
                        with st.expander("🧪 Hardware Test Controls"):
                            test_appliances = ['FAN', 'LIGHT', 'FRIDGE', 'TV', 'WASHING_MACHINE', 'MOBILE_CHARGER']
                            test_app = st.selectbox("Test Device:", test_appliances, key="hw_test_app")
                            test_pwr = st.slider("Power %:", 0, 100, 0, key="hw_test_pwr")
                            
                            col1, col2 = st.columns(2)
                            with col1:
                                if st.button("▶️ Apply"):
                                    set_appliance_power_hw(test_app, test_pwr, True)
                                    st.success(f"Set {test_app}: {test_pwr}%")
                            with col2:
                                if st.button("⏹️ Stop"):
                                    set_appliance_pwm(test_app, 0, False)
                else:
                    st.info("🔧 GPIO not available - using simulated mode")
            else:
                st.info("GPIO PWM disabled")
                # Cleanup if disabled
                if st.session_state.gpio_pwm_objects:
                    cleanup_gpio_pwm()

        st.divider()
        
        # Real-time Simulation controls
        st.subheader("🎮 Live Simulation")
        
        # Simulation status
        if st.session_state.simulation_running:
            st.success("🟢 Running")
            if st.button("⏸️ Pause Simulation"):
                stop_simulation()
                st.rerun()
        else:
            st.error("🔴 Stopped")
            if st.button("▶️ Start Simulation", type="primary"):
                start_simulation()
                st.rerun()
        
        # Current time display
        current_time = slot_to_time_string(st.session_state.current_slot)
        st.metric("⏰ Current Time", current_time)
        
        # Simulation speed control
        speed = st.selectbox(
            "🚀 Speed:", 
            [0.5, 1, 2, 5, 10], 
            index=[0.5, 1, 2, 5, 10].index(st.session_state.get('simulation_speed', 1))
        )
        st.session_state.simulation_speed = speed
        
        if st.button("🔄 Reset to Start"):
            reset_simulation()
            st.rerun()
        
        st.divider()
        
        # Schedule Generation controls
        st.subheader("� Schedule Generation")
        
        if st.button("Generate New Schedule", type="primary"):
            generate_new_schedule(dashboard_state, selected_mode)
        
        if st.button("Run Quick Demo"):
            run_demo_simulation(dashboard_state, selected_mode)
        
        if st.button("Reset System"):
            reset_system()
        
        st.divider()
        
        # Data generation controls
        st.subheader("📊 Data Generation")
        
        if st.button("New Pricing Profile"):
            st.session_state.pricing_profile = generate_varied_pricing()
            st.success("New pricing profile generated!")
        
        if st.button("New Renewable Profile"):
            st.session_state.renewable_profile = generate_varied_renewable()
            st.success("New renewable profile generated!")
        
        # File operations
        st.divider()
        st.subheader("💾 Export/Import")
        
        if st.button("Export Results"):
            export_results()
        
        # Upload schedule file
        uploaded_file = st.file_uploader("Import Schedule", type=['json'])
        if uploaded_file:
            import_schedule(uploaded_file)
    
    # Main dashboard content
    col1, col2, col3, col4 = st.columns(4)
    
    # Key metrics
    with col1:
        if st.session_state.current_schedule:
            total_cost = calculate_total_cost(
                st.session_state.current_schedule,
                st.session_state.pricing_profile
            )
            st.metric("💰 Total Cost", f"${total_cost:.2f}")
        else:
            st.metric("💰 Total Cost", "N/A")
    
    with col2:
        current_load = calculate_current_load(
            st.session_state.current_schedule,
            st.session_state.current_slot
        )
        st.metric("⚡ Current Load", f"{current_load:.0f}W")
    
    with col3:
        if st.session_state.current_schedule:
            par = calculate_par(st.session_state.current_schedule)
            st.metric("📊 Peak-to-Avg Ratio", f"{par:.2f}")
        else:
            st.metric("📊 Peak-to-Avg Ratio", "N/A")
    
    with col4:
        num_active = count_active_appliances(
            st.session_state.current_schedule,
            st.session_state.current_slot
        )
        st.metric("🏠 Active Appliances", f"{num_active}/6")
    
    st.divider()
    
    # Main content tabs
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📈 Real-time Monitoring",
        "🗓️ Daily Schedule", 
        "💡 Appliance Control",
        "� Hardware Circuits",
        "�📊 Analytics",
        "⚙️ System Status"
    ])
    
    with tab1:
        show_real_time_monitoring(dashboard_state)
    
    with tab2:
        show_daily_schedule(dashboard_state)
    
    with tab3:
        show_appliance_control(dashboard_state)
    
    with tab4:
        show_hardware_visualization(dashboard_state)
    
    with tab5:
        show_analytics(dashboard_state)
    
    with tab6:
        show_system_status(dashboard_state)

def show_real_time_monitoring(dashboard_state):
    """Display real-time monitoring charts."""
    
    st.subheader("📈 Real-time Energy Monitoring")
    
    # Create time slots for x-axis
    time_slots = [slot_to_time_string(i) for i in range(96)]
    
    # Load profile chart
    load_profile = calculate_load_profile(st.session_state.current_schedule)
    
    fig_load = go.Figure()
    fig_load.add_trace(go.Scatter(
        x=time_slots,
        y=load_profile,
        mode='lines+markers',
        name='Power Load',
        line=dict(color='#1f77b4', width=3),
        fill='tonexty'
    ))
    
    # Add capacity limit line
    fig_load.add_hline(
        y=3000,
        line_dash="dash",
        line_color="red",
        annotation_text="Max Capacity (3000W)"
    )
    
    fig_load.update_layout(
        title="Power Load Profile",
        xaxis_title="Time",
        yaxis_title="Power (W)",
        hovermode='x unified',
        height=400
    )
    
    st.plotly_chart(fig_load, config={"displayModeBar": False})
    
    # Cost and renewable charts
    col1, col2 = st.columns(2)
    
    with col1:
        # Pricing profile
        fig_price = go.Figure()
        fig_price.add_trace(go.Scatter(
            x=time_slots,
            y=st.session_state.pricing_profile,
            mode='lines',
            name='Electricity Price',
            line=dict(color='orange', width=2)
        ))
        
        fig_price.update_layout(
            title="Electricity Pricing",
            xaxis_title="Time",
            yaxis_title="Price ($/kWh)",
            height=300
        )
        
        st.plotly_chart(fig_price, config={"displayModeBar": False})
    
    with col2:
        # Renewable generation
        fig_renewable = go.Figure()
        fig_renewable.add_trace(go.Scatter(
            x=time_slots,
            y=st.session_state.renewable_profile,
            mode='lines',
            name='Solar Generation',
            line=dict(color='green', width=2),
            fill='tonexty'
        ))
        
        fig_renewable.update_layout(
            title="Renewable Generation",
            xaxis_title="Time",
            yaxis_title="Power (kW)",
            height=300
        )
        
        st.plotly_chart(fig_renewable, config={"displayModeBar": False})
    
    # Current time indicator
    current_time = slot_to_time_string(st.session_state.current_slot)
    st.info(f"🕐 Current simulation time: **{current_time}**")

    # Battery and Raspberry Pi panels
    colb1, colb2 = st.columns([1, 1])

    with colb1:
        st.subheader("🔋 Battery (Simulated)")
        # Compute current load and renewable in kW
        load_w = calculate_current_load(st.session_state.current_schedule, st.session_state.current_slot)
        load_kw = load_w / 1000.0
        renewable_kw = st.session_state.renewable_profile[st.session_state.current_slot]

        battery = update_battery_model(st.session_state.current_slot, load_kw, renewable_kw)

        st.metric("State of Charge (SOC)", f"{battery['soc']*100:.1f}%")
        st.metric("Battery Power", f"{battery['power_kw']:.2f} kW")

    with colb2:
        st.subheader("🖥️ Device / Raspberry Pi Status")
        pi = get_pi_metrics()
        if pi.get('mode') == 'remote' and pi.get('note'):
            st.warning(pi.get('note'))

        st.write(f"**Host:** {pi.get('hostname', 'unknown')}  ")
        if 'cpu_percent' in pi:
            st.progress(int(min(100, max(0, pi['cpu_percent']))), text=f"CPU: {pi['cpu_percent']:.1f}%")
            st.write(f"Memory: {pi.get('mem_percent',0):.1f}%  • Disk: {pi.get('disk_percent',0):.1f}%")
            if pi.get('cpu_temp') is not None:
                st.write(f"Temperature: {pi['cpu_temp']:.1f} °C")
            st.write(f"Uptime: {int(pi.get('uptime',0))}s")
        else:
            st.info("Pi metrics not available (simulated) ")

def show_daily_schedule(dashboard_state):
    """Display daily schedule visualization."""
    
    st.subheader("🗓️ Daily Appliance Schedule")
    
    if not st.session_state.current_schedule:
        st.warning("No schedule generated yet. Use the control panel to generate a schedule.")
        return
    
    # Create Gantt chart
    gantt_data = []
    
    for app_name, slots in st.session_state.current_schedule.items():
        if slots:
            appliance = dashboard_state.appliance_manager.get_appliance_by_name(app_name)
            
            # Group consecutive slots
            slot_groups = []
            current_group = [slots[0]]
            
            for i in range(1, len(slots)):
                if slots[i] == slots[i-1] + 1:
                    current_group.append(slots[i])
                else:
                    slot_groups.append(current_group)
                    current_group = [slots[i]]
            slot_groups.append(current_group)
            
            # Create entries for each group
            for group in slot_groups:
                start_time = slot_to_time_string(group[0])
                end_time = slot_to_time_string(group[-1])
                
                gantt_data.append({
                    'Appliance': app_name,
                    'Start': start_time,
                    'End': end_time,
                    'Power': appliance.power_consumption if appliance else 0,
                    'Priority': appliance.priority if appliance else 0
                })
    
    if gantt_data:
        df_gantt = pd.DataFrame(gantt_data)
        
        # Create Gantt chart using plotly
        fig_gantt = px.timeline(
            df_gantt,
            x_start="Start",
            x_end="End",
            y="Appliance",
            color="Power",
            title="Appliance Schedule Timeline",
            color_continuous_scale="Viridis"
        )
        
        fig_gantt.update_layout(height=400)
        st.plotly_chart(fig_gantt, config={"displayModeBar": False})
        
        # Schedule table
        st.subheader("📋 Schedule Details")
        st.dataframe(df_gantt)
    
    # Calculate and display savings
    baseline_cost = calculate_baseline_cost(st.session_state.pricing_profile)
    optimized_cost = calculate_total_cost(
        st.session_state.current_schedule,
        st.session_state.pricing_profile
    )
    
    savings = max(0, baseline_cost - optimized_cost)
    savings_percent = (savings / baseline_cost * 100) if baseline_cost > 0 else 0
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("💸 Baseline Cost", f"${baseline_cost:.2f}")
    
    with col2:
        st.metric("💰 Optimized Cost", f"${optimized_cost:.2f}")
    
    with col3:
        st.metric(
            "💚 Savings",
            f"${savings:.2f}",
            delta=f"{savings_percent:.1f}%"
        )

def show_appliance_control(dashboard_state):
    """Display manual appliance control interface with enhanced GPIO PWM integration."""
    
    st.subheader("🏠 Smart Home Appliance Control")
    
    # Current appliance states with enhanced GPIO integration
    st.write("**Live Appliance Dashboard:**")
    # Show appliance cards with enhanced visuals and GPIO PWM controls
    appliance_cols = st.columns(len(dashboard_state.appliance_manager.appliances))
    for idx, appliance in enumerate(dashboard_state.appliance_manager.appliances):
        col = appliance_cols[idx]
        with col:
            is_active = (
                appliance.name in st.session_state.current_schedule and
                st.session_state.current_slot in st.session_state.current_schedule[appliance.name]
            )

            # Simple icon mapping
            icon_map = {
                'FRIDGE': '🧊',
                'TV': '📺',
                'WASHING_MACHINE': '🧺',
                'FAN': '🌀',
                'MOBILE_CHARGER': '📱',
                'LIGHT': '💡'
            }
            icon = icon_map.get(appliance.name, '�')

            st.markdown(f"<div style='text-align:center'>\n"
                        f"<div style='font-size:28px'>{icon}</div>\n"
                        f"<b>{appliance.name}</b>\n"
                        f"</div>", unsafe_allow_html=True)

            st.write(f"{appliance.power_consumption} W")

            # ON/OFF toggle
            toggle_key = f"toggle_{appliance.name}"
            new_state = st.button("Turn OFF" if is_active else "Turn ON", key=toggle_key)
            if new_state:
                toggle_appliance_manual(appliance.name, not is_active)

            # PWM slider for appliances that support it (Fan, Light)
            if appliance.name in ['FAN', 'LIGHT']:
                pwm_key = f"pwm_{appliance.name}"
                current_pwm = st.session_state.appliance_pwm.get(appliance.name, 100)
                new_pwm = st.slider("Duty (%)", min_value=0, max_value=100, value=int(current_pwm), key=pwm_key)
                st.session_state.appliance_pwm[appliance.name] = new_pwm
                st.write(f"Duty: {new_pwm}%")
                
                # Apply hardware control if enabled and appliance is on
                if st.session_state.get('hardware_enabled', False) and is_active:
                    set_appliance_power_hw(appliance.name, new_pwm, True)
                # Fallback to legacy GPIO if enabled
                elif st.session_state.get('gpio_enabled', False) and is_active:
                    set_appliance_pwm(appliance.name, new_pwm, True)
    
    # Hardware Status indicator
    if st.session_state.get('hardware_enabled', False):
        if st.session_state.get('hardware_connected', False):
            hw_mode = getattr(st.session_state.get('hardware_interface'), 'mode', 'unknown')
            st.success(f"🔌 Hardware Control Active ({hw_mode.upper()})")
            
            # Show hardware sensors if available
            if 'hardware_sensors' in st.session_state:
                sensors = st.session_state.hardware_sensors
                sensor_cols = st.columns(4)
                with sensor_cols[0]:
                    st.metric("Temperature", f"{sensors.get('temperature', 0):.1f}°C")
                with sensor_cols[1]:
                    st.metric("Humidity", f"{sensors.get('humidity', 0):.1f}%")
                with sensor_cols[2]:
                    st.metric("Voltage", f"{sensors.get('voltage', 0):.1f}V")
                with sensor_cols[3]:
                    st.metric("Current", f"{sensors.get('current', 0):.2f}A")
        else:
            st.info("🔌 Hardware Control Enabled (Click Connect in sidebar)")
    elif st.session_state.get('gpio_enabled', False):
        gpio_count = len(st.session_state.gpio_pwm_objects)
        if gpio_count > 0:
            st.success(f"🔌 Legacy GPIO Control Active ({gpio_count} pins)")
        else:
            st.info("🔌 GPIO Control Enabled (Click Initialize in sidebar)")
    else:
        st.info("🔌 Hardware Control: Simulated Mode")
    
    st.divider()
    
    # Appliance information
    st.subheader("📝 Appliance Information")
    
    selected_appliance = st.selectbox(
        "Select appliance for details:",
        options=[app.name for app in dashboard_state.appliance_manager.appliances]
    )
    
    if selected_appliance:
        appliance = dashboard_state.appliance_manager.get_appliance_by_name(selected_appliance)
        
        if appliance:
            col1, col2 = st.columns(2)
            
            with col1:
                st.write(f"**Power Consumption:** {appliance.power_consumption}W")
                st.write(f"**Duration:** {appliance.duration} slots ({appliance.duration * 0.25:.1f} hours)")
                st.write(f"**Priority:** {appliance.priority}/10")
            
            with col2:
                st.write(f"**Type:** {appliance.appliance_type.value}")
                st.write(f"**Pin Number:** {appliance.pin_number}")
                
                if appliance.user_preferred_slots:
                    pref_times = [slot_to_time_string(slot) for slot in appliance.user_preferred_slots[:3]]
                    st.write(f"**Preferred Times:** {', '.join(pref_times)}...")

def show_analytics(dashboard_state):
    """Display enhanced analytics with real-time power consumption graphs."""
    
    st.subheader("📊 Power Consumption Analytics & Live Metrics")
    
    # Simulation control panel
    st.markdown("### 🎮 Simulation Control")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        if st.button("▶️ Start Simulation", type="primary"):
            start_simulation()
    
    with col2:
        if st.button("⏸️ Pause", type="secondary"):
            stop_simulation()
    
    with col3:
        if st.button("🔄 Reset"):
            reset_simulation()
    
    with col4:
        speed = st.selectbox("Speed:", [0.5, 1, 2, 5, 10], index=1)
        st.session_state.simulation_speed = speed
    
    # Update simulation cycle
    update_simulation_cycle()
    
    # Real-time status
    col1, col2, col3 = st.columns(3)
    with col1:
        status = "🟢 Running" if st.session_state.simulation_running else "🔴 Stopped"
        st.metric("Simulation Status", status)
    
    with col2:
        current_time = slot_to_time_string(st.session_state.current_slot)
        st.metric("Current Time", current_time)
    
    with col3:
        current_power = calculate_current_load(st.session_state.current_schedule, st.session_state.current_slot)
        st.metric("Current Load", f"{current_power:.0f} W")
    
    st.divider()
    
    # Live Power Consumption Graphs
    sim_data = st.session_state.simulation_data
    
    if len(sim_data['timestamps']) > 1:
        st.markdown("### ⚡ Live Power Consumption")
        
        # Main power consumption chart
        fig_power = go.Figure()
        
        # Total power consumption
        fig_power.add_trace(go.Scatter(
            x=sim_data['timestamps'],
            y=sim_data['total_power'],
            mode='lines+markers',
            name='Total Power',
            line=dict(color='#FF6B6B', width=3),
            fill='tonexty'
        ))
        
        # Renewable power
        fig_power.add_trace(go.Scatter(
            x=sim_data['timestamps'],
            y=sim_data['renewable_power'],
            mode='lines',
            name='Renewable Power',
            line=dict(color='#4ECDC4', width=2),
            fill='tozeroy'
        ))
        
        # Grid power (net consumption)
        fig_power.add_trace(go.Scatter(
            x=sim_data['timestamps'],
            y=sim_data['grid_power'],
            mode='lines',
            name='Grid Power',
            line=dict(color='#FFE66D', width=2, dash='dash')
        ))
        
        fig_power.update_layout(
            title="Real-time Power Consumption",
            xaxis_title="Time",
            yaxis_title="Power (W)",
            hovermode='x unified',
            height=400
        )
        
        st.plotly_chart(fig_power, config={"displayModeBar": False})
        
        # Cost and efficiency metrics
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### 💰 Cost Analysis")
            
            # Real-time cost chart
            fig_cost = go.Figure()
            fig_cost.add_trace(go.Scatter(
                x=sim_data['timestamps'],
                y=np.cumsum(sim_data['costs']),
                mode='lines+markers',
                name='Cumulative Cost',
                line=dict(color='#FF9F43', width=3),
                fill='tonexty'
            ))
            
            fig_cost.update_layout(
                title="Cumulative Energy Cost",
                xaxis_title="Time",
                yaxis_title="Cost ($)",
                height=300
            )
            
            st.plotly_chart(fig_cost, config={"displayModeBar": False})
        
        with col2:
            st.markdown("### 🏠 Appliance Activity")
            
            # Active appliances chart
            fig_appliances = go.Figure()
            fig_appliances.add_trace(go.Bar(
                x=sim_data['timestamps'],
                y=sim_data['active_appliances'],
                name='Active Appliances',
                marker_color='#A8E6CF'
            ))
            
            fig_appliances.update_layout(
                title="Active Appliances Count",
                xaxis_title="Time",
                yaxis_title="Number of Appliances",
                height=300
            )
            
            st.plotly_chart(fig_appliances, config={"displayModeBar": False})
        
        # Energy efficiency metrics
        st.markdown("### 📈 Energy Efficiency Metrics")
        col1, col2, col3, col4 = st.columns(4)
        
        if len(sim_data['total_power']) > 0:
            avg_power = np.mean(sim_data['total_power'])
            max_power = np.max(sim_data['total_power'])
            total_cost = np.sum(sim_data['costs'])
            renewable_ratio = np.mean(np.array(sim_data['renewable_power']) / (np.array(sim_data['total_power']) + 1e-6))
            
            with col1:
                st.metric("Avg Power", f"{avg_power:.1f} W")
            with col2:
                st.metric("Peak Power", f"{max_power:.1f} W")
            with col3:
                st.metric("Total Cost", f"${total_cost:.3f}")
            with col4:
                st.metric("Renewable %", f"{renewable_ratio*100:.1f}%")
    
    else:
        st.info("🚀 Start the simulation to see live power consumption graphs!")
    
    st.divider()
    
    # Static schedule analysis (if available)
    if st.session_state.current_schedule:
        st.markdown("### 📊 Schedule Analysis")
        
        # Performance metrics
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Energy Metrics**")
            
            total_energy = calculate_total_energy(st.session_state.current_schedule)
            peak_load = max(calculate_load_profile(st.session_state.current_schedule))
            avg_load = np.mean(calculate_load_profile(st.session_state.current_schedule))
            load_factor = avg_load / peak_load if peak_load > 0 else 0
            
            st.metric("⚡ Total Energy", f"{total_energy:.2f} kWh")
            st.metric("📈 Peak Load", f"{peak_load:.0f} W")
            st.metric("📊 Load Factor", f"{load_factor:.2%}")
        
        with col2:
            st.write("**Cost Metrics**")
            
            total_cost = calculate_total_cost(
                st.session_state.current_schedule,
                st.session_state.pricing_profile
            )
            avg_price = np.mean(st.session_state.pricing_profile)
            cost_per_kwh = total_cost / total_energy if total_energy > 0 else 0
            
            st.metric("💰 Total Cost", f"${total_cost:.2f}")
            st.metric("💵 Avg Price", f"${avg_price:.3f}/kWh")
            st.metric("💸 Effective Rate", f"${cost_per_kwh:.3f}/kWh")
        
        # Daily load profile comparison
        st.markdown("### 📈 Daily Load Profile")
        
        time_slots = [slot_to_time_string(i) for i in range(96)]
        load_profile = calculate_load_profile(st.session_state.current_schedule)
        renewable_profile = [x * 1000 for x in st.session_state.renewable_profile]  # Convert to watts
        
        fig_daily = go.Figure()
        
        # Scheduled load
        fig_daily.add_trace(go.Scatter(
            x=time_slots[::4],  # Show every hour
            y=load_profile[::4],
            mode='lines+markers',
            name='Scheduled Load',
            line=dict(color='#FF6B6B', width=2)
        ))
        
        # Renewable generation
        fig_daily.add_trace(go.Scatter(
            x=time_slots[::4],
            y=renewable_profile[::4],
            mode='lines',
            name='Renewable Generation',
            line=dict(color='#4ECDC4', width=2),
            fill='tozeroy'
        ))
        
        # Highlight current time
        if st.session_state.simulation_running:
            current_time = slot_to_time_string(st.session_state.current_slot)
            # Find the index of current time in the displayed time slots
            displayed_slots = time_slots[::4]  # Every hour
            try:
                current_index = displayed_slots.index(current_time)
                # Use add_shape for categorical axes instead of add_vline
                fig_daily.add_shape(
                    type="line",
                    x0=current_index,
                    x1=current_index,
                    y0=0,
                    y1=1,
                    yref="paper",
                    line=dict(color="red", dash="dash", width=2)
                )
                # Add annotation
                fig_daily.add_annotation(
                    x=current_index,
                    y=1,
                    yref="paper",
                    text="Current Time",
                    showarrow=True,
                    arrowhead=1,
                    ax=0,
                    ay=-30
                )
            except ValueError:
                # Current time not in displayed slots, skip vline
                pass
        
        fig_daily.update_layout(
            title="24-Hour Load and Renewable Profile",
            xaxis_title="Time of Day",
            yaxis_title="Power (W)",
            hovermode='x unified',
            height=400,
            xaxis=dict(tickangle=45)
        )
        
        st.plotly_chart(fig_daily, config={"displayModeBar": False})
        
        # Algorithm comparison
        st.markdown("### 🏆 Algorithm Comparison")
        if st.button("Run Algorithm Comparison"):
            run_algorithm_comparison(dashboard_state)
    
    else:
        st.warning("📝 Generate a schedule first to view detailed analytics.")
    
    # PAR and efficiency analysis
    if len(st.session_state.metrics_history) > 1:
        st.markdown("### 📈 Performance History")
        
        df_history = pd.DataFrame(st.session_state.metrics_history)
        
        fig_history = go.Figure()
        
        # Cost history
        fig_history.add_trace(go.Scatter(
            x=df_history['timestamp'],
            y=df_history['cost'],
            mode='lines+markers',
            name='Cost ($)',
            yaxis='y'
        ))
        
        # PAR history (secondary y-axis)
        fig_history.add_trace(go.Scatter(
            x=df_history['timestamp'],
            y=df_history['par'],
            mode='lines+markers',
            name='PAR',
            yaxis='y2'
        ))
        
        fig_history.update_layout(
            title="Performance Metrics Over Time",
            xaxis_title="Time",
            yaxis=dict(title="Cost ($)", side="left"),
            yaxis2=dict(title="Peak-to-Average Ratio", side="right", overlaying="y"),
            height=400
        )
        
        st.plotly_chart(fig_history, config={"displayModeBar": False})
    
    load_profile = calculate_load_profile(st.session_state.current_schedule)
    load_df = pd.DataFrame({
        'Time': [slot_to_time_string(i) for i in range(96)],
        'Load': load_profile
    })
    
    # Histogram of load values
    fig_hist = px.histogram(
        load_df,
        x='Load',
        nbins=20,
        title="Load Distribution",
        labels={'Load': 'Power (W)', 'count': 'Frequency'}
    )
    
    st.plotly_chart(fig_hist, config={"displayModeBar": False})

def show_system_status(dashboard_state):
    """Display system status and configuration."""
    
    st.subheader("⚙️ System Status")
    
    # System information
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**System Configuration**")
        st.write(f"Total Appliances: {len(dashboard_state.appliance_manager.appliances)}")
        shiftable_count = len(dashboard_state.appliance_manager.get_shiftable_appliances())
        st.write(f"Shiftable Appliances: {shiftable_count}")
        st.write(f"Max Load Capacity: 3000W")
        st.write(f"Time Slots per Day: 96")
        
    with col2:
        st.write("**Current Status**")
        st.write(f"Current Time Slot: {st.session_state.current_slot}")
        st.write(f"Current Time: {slot_to_time_string(st.session_state.current_slot)}")
        
        if st.session_state.current_schedule:
            scheduled_count = len(st.session_state.current_schedule)
            st.write(f"Scheduled Appliances: {scheduled_count}")
        else:
            st.write("Scheduled Appliances: 0")
    
    # Battery summary
    st.subheader("🔋 Battery Summary")
    soc = st.session_state.get('battery_soc', 0.0)
    battery_power = st.session_state.get('battery_power', 0.0)
    st.metric("State of Charge", f"{soc*100:.1f}%")
    st.metric("Battery Power", f"{battery_power:.2f} kW")

    # Pi mode info
    st.subheader("🔌 Device Integration")
    st.write(f"Pi Mode: {st.session_state.get('pi_mode', 'simulated')}")
    if st.session_state.get('pi_mode') == 'remote':
        st.write(f"Remote Host: {st.session_state.get('pi_remote_host', '')}")
    
    # Performance history
    if st.session_state.metrics_history:
        st.subheader("📈 Performance History")
        
        df_history = pd.DataFrame(st.session_state.metrics_history)
        
        if not df_history.empty:
            fig_history = px.line(
                df_history,
                x='timestamp',
                y=['cost', 'par'],
                title="Performance Over Time"
            )
            
            st.plotly_chart(fig_history, config={"displayModeBar": False})
    
    # Debug information
    with st.expander("🔧 Debug Information"):
        st.write("**Session State:**")
        st.json({
            'simulation_running': st.session_state.simulation_running,
            'current_slot': st.session_state.current_slot,
            'schedule_count': len(st.session_state.current_schedule),
            'metrics_count': len(st.session_state.metrics_history)
        })
        
        if st.session_state.current_schedule:
            st.write("**Current Schedule:**")
            st.json(st.session_state.current_schedule)

# Helper functions
def generate_new_schedule(dashboard_state, mode):
    """Generate a new optimized schedule."""
    
    with st.spinner("Generating optimized schedule..."):
        try:
            result = dashboard_state.scheduler.schedule_appliances(
                st.session_state.pricing_profile,
                st.session_state.renewable_profile,
                mode
            )
            
            st.session_state.current_schedule = result.schedule
            
            # Add to metrics history
            st.session_state.metrics_history.append({
                'timestamp': datetime.now(),
                'mode': mode.value,
                'cost': result.metrics.total_cost,
                'par': result.metrics.peak_to_average_ratio,
                'computation_time': result.metrics.computation_time
            })
            
            st.success(f"Schedule generated using {mode.value}!")
            st.balloons()
            
        except Exception as e:
            st.error(f"Failed to generate schedule: {str(e)}")

def run_demo_simulation(dashboard_state, mode):
    """Run a quick demo simulation."""
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    for i in range(24):  # Simulate 24 hours quickly
        slot = i * 4  # Every 4th slot (hourly)
        st.session_state.current_slot = slot
        
        status_text.text(f"Simulating {slot_to_time_string(slot)}...")
        progress_bar.progress((i + 1) / 24)
        
        time.sleep(0.1)  # Brief pause for animation
    
    status_text.text("Demo simulation completed!")
    st.success("Demo simulation finished!")

def reset_system():
    """Reset the system to initial state."""
    st.session_state.current_schedule = {}
    st.session_state.current_slot = 0
    st.session_state.simulation_running = False
    st.session_state.metrics_history = []
    st.success("System reset!")

def generate_varied_pricing():
    """Generate a varied pricing profile."""
    base_pricing = create_sample_pricing_profile()
    import random
    multiplier = random.uniform(0.8, 1.5)
    return [price * multiplier for price in base_pricing]

def generate_varied_renewable():
    """Generate a varied renewable profile."""
    base_renewable = create_sample_renewable_profile()
    import random
    weather_factor = random.choice([0.3, 0.7, 1.0, 1.2])
    return [gen * weather_factor for gen in base_renewable]

def calculate_total_cost(schedule, pricing_profile):
    """Calculate total cost of schedule."""
    total_cost = 0.0
    
    appliance_manager = ApplianceManager()
    
    for app_name, slots in schedule.items():
        appliance = appliance_manager.get_appliance_by_name(app_name)
        if appliance:
            for slot in slots:
                if 0 <= slot < 96:
                    energy_kwh = (appliance.power_consumption * 0.25) / 1000
                    cost = energy_kwh * pricing_profile[slot]
                    total_cost += cost
    
    return total_cost

def calculate_load_profile(schedule):
    """Calculate load profile from schedule."""
    load_profile = [0.0] * 96
    
    appliance_manager = ApplianceManager()
    
    for app_name, slots in schedule.items():
        appliance = appliance_manager.get_appliance_by_name(app_name)
        if appliance:
            for slot in slots:
                if 0 <= slot < 96:
                    load_profile[slot] += appliance.power_consumption
    
    return load_profile

def calculate_current_load(schedule, current_slot):
    """Calculate current load at specific slot."""
    load_profile = calculate_load_profile(schedule)
    if 0 <= current_slot < len(load_profile):
        return load_profile[current_slot]
    return 0.0

def calculate_par(schedule):
    """Calculate Peak-to-Average Ratio."""
    load_profile = calculate_load_profile(schedule)
    peak_load = max(load_profile) if load_profile else 0
    avg_load = np.mean(load_profile) if load_profile else 0
    return peak_load / avg_load if avg_load > 0 else 0

def count_active_appliances(schedule, current_slot):
    """Count active appliances at current slot."""
    count = 0
    for app_name, slots in schedule.items():
        if current_slot in slots:
            count += 1
    return count

def calculate_total_energy(schedule):
    """Calculate total energy consumption."""
    total_energy = 0.0
    
    appliance_manager = ApplianceManager()
    
    for app_name, slots in schedule.items():
        appliance = appliance_manager.get_appliance_by_name(app_name)
        if appliance:
            energy_kwh = len(slots) * (appliance.power_consumption * 0.25) / 1000
            total_energy += energy_kwh
    
    return total_energy

def calculate_baseline_cost(pricing_profile):
    """Calculate baseline cost with naive scheduling."""
    appliance_manager = ApplianceManager()
    baseline_cost = 0.0
    
    for appliance in appliance_manager.appliances:
        start_slot = appliance.earliest_start
        for i in range(appliance.duration):
            slot = start_slot + i
            if slot < 96:
                energy_kwh = (appliance.power_consumption * 0.25) / 1000
                baseline_cost += energy_kwh * pricing_profile[slot]
    
    return baseline_cost

def toggle_appliance_manual(appliance_name, new_state):
    """Toggle appliance state manually."""
    # This is a simplified version for dashboard demo
    # In real implementation, this would send commands to Arduino
    if appliance_name not in st.session_state.current_schedule:
        st.session_state.current_schedule[appliance_name] = []
    
    current_slot = st.session_state.current_slot
    
    if new_state and current_slot not in st.session_state.current_schedule[appliance_name]:
        st.session_state.current_schedule[appliance_name].append(current_slot)
    elif not new_state and current_slot in st.session_state.current_schedule[appliance_name]:
        st.session_state.current_schedule[appliance_name].remove(current_slot)
    
    st.success(f"{appliance_name} {'turned ON' if new_state else 'turned OFF'}")

def run_algorithm_comparison(dashboard_state):
    """Run comparison of different algorithms."""
    
    algorithms = [
        SchedulingMode.RULE_BASED,
        SchedulingMode.MKP_ONLY,
        SchedulingMode.HYBRID_RULE_MKP
    ]
    
    results = []
    
    progress_bar = st.progress(0)
    
    for i, mode in enumerate(algorithms):
        result = dashboard_state.scheduler.schedule_appliances(
            st.session_state.pricing_profile,
            st.session_state.renewable_profile,
            mode
        )
        
        results.append({
            'Algorithm': mode.value,
            'Cost': result.metrics.total_cost,
            'PAR': result.metrics.peak_to_average_ratio,
            'Time': result.metrics.computation_time,
            'Success Rate': result.metrics.success_rate
        })
        
        progress_bar.progress((i + 1) / len(algorithms))
    
    df_comparison = pd.DataFrame(results)
    st.dataframe(df_comparison)
    
    # Visualization
    fig_comparison = px.bar(
        df_comparison,
        x='Algorithm',
        y=['Cost', 'PAR'],
        title="Algorithm Performance Comparison",
        barmode='group'
    )
    
    st.plotly_chart(fig_comparison, config={"displayModeBar": False})

def export_results():
    """Export current results to JSON."""
    export_data = {
        'timestamp': datetime.now().isoformat(),
        'current_schedule': st.session_state.current_schedule,
        'pricing_profile': st.session_state.pricing_profile,
        'renewable_profile': st.session_state.renewable_profile,
        'metrics_history': st.session_state.metrics_history
    }
    
    st.download_button(
        label="Download Results (JSON)",
        data=json.dumps(export_data, indent=2, default=str),
        file_name=f"energy_schedule_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
        mime="application/json"
    )

def import_schedule(uploaded_file):
    """Import schedule from uploaded file."""
    try:
        data = json.load(uploaded_file)
        if 'current_schedule' in data:
            st.session_state.current_schedule = data['current_schedule']
            st.success("Schedule imported successfully!")
        else:
            st.error("Invalid file format")
    except Exception as e:
        st.error(f"Failed to import schedule: {str(e)}")


# ---------------- Raspberry Pi and Battery helpers ----------------
def get_pi_metrics():
    """Return Raspberry Pi / device metrics depending on mode.
    If local and psutil available, return real metrics. Otherwise return simulated metrics.
    """
    mode = st.session_state.get('pi_mode', 'simulated')

    if mode == 'local' and psutil is not None:
        try:
            cpu = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory().percent
            disk = psutil.disk_usage('/').percent if shutil.disk_usage('/') else 0
            uptime = time.time() - psutil.boot_time()
            # Temperature (may not be available)
            try:
                temps = psutil.sensors_temperatures()
                cpu_temp = None
                for k, v in temps.items():
                    if v:
                        cpu_temp = v[0].current
                        break
            except Exception:
                cpu_temp = None

            return {
                'mode': 'local',
                'cpu_percent': cpu,
                'mem_percent': mem,
                'disk_percent': disk,
                'cpu_temp': cpu_temp,
                'uptime': uptime,
                'hostname': platform.node()
            }
        except Exception:
            # fallback to simulated
            mode = 'simulated'

    if mode == 'remote':
        # Remote: we didn't implement SSH polling here; show placeholder
        host = st.session_state.get('pi_remote_host', '')
        return {
            'mode': 'remote',
            'hostname': host or 'remote-pi',
            'note': 'Remote metrics require SSH setup (not enabled)'
        }

    # Simulated metrics
    return simulate_pi_metrics()


def simulate_pi_metrics():
    """Generate plausible simulated Pi metrics."""
    import random
    return {
        'mode': 'simulated',
        'cpu_percent': random.uniform(5, 35),
        'mem_percent': random.uniform(20, 60),
        'disk_percent': random.uniform(10, 70),
        'cpu_temp': random.uniform(35, 60),
        'uptime': random.uniform(3600, 86400),
        'hostname': 'simulated-pi'
    }


def update_battery_model(slot_index: int, load_kw: float, renewable_kw: float):
    """Simple battery model: charge when renewable exceeds load, discharge when load>renewable.
    Updates st.session_state.battery_soc and battery_power (kW).
    """
    # Configurable parameters
    capacity_kwh = 5.0  # small home battery
    max_power_kw = 3.0

    soc = st.session_state.get('battery_soc', 0.5)

    net = renewable_kw - load_kw
    # If net > 0, charge; if net < 0, discharge
    power = max(-max_power_kw, min(max_power_kw, net))

    # Convert power (kW) to energy in this 15-min slot
    energy_delta = power * 0.25
    soc = max(0.0, min(1.0, soc + energy_delta / capacity_kwh))

    st.session_state.battery_soc = soc
    st.session_state.battery_power = power

    return {'soc': soc, 'power_kw': power}


# ---------------- SIMULATION CYCLE & LIVE UPDATES ----------------
def update_simulation_cycle():
    """Update the simulation cycle with time progression and data collection."""
    if not st.session_state.get('simulation_running', False):
        return
    
    current_time = time.time()
    last_time = st.session_state.get('last_simulation_time', current_time)
    time_diff = current_time - last_time
    speed = st.session_state.get('simulation_speed', 1)
    
    # Update simulation every 2 seconds (real time) = 1 time slot (15 min simulation time)
    if time_diff >= (2.0 / speed):
        st.session_state.current_slot = (st.session_state.current_slot + 1) % 96
        st.session_state.last_simulation_time = current_time
        
        # Collect simulation data
        collect_simulation_metrics()
        
        # Auto-refresh the page to show updates
        st.rerun()

def collect_simulation_metrics():
    """Collect real-time metrics for the simulation."""
    current_slot = st.session_state.current_slot
    current_time = slot_to_time_string(current_slot)
    
    # Calculate current power consumption
    total_power = calculate_current_load(st.session_state.current_schedule, current_slot)
    renewable_power = st.session_state.renewable_profile[current_slot] * 1000  # Convert to watts
    grid_power = max(0, total_power - renewable_power)
    current_cost = calculate_slot_cost(total_power, current_slot)
    
    # Count active appliances
    active_appliances = count_active_appliances(st.session_state.current_schedule, current_slot)
    
    # Update simulation data
    sim_data = st.session_state.simulation_data
    
    # Keep only last 50 data points for performance
    max_points = 50
    for key in sim_data:
        if len(sim_data[key]) >= max_points:
            sim_data[key] = sim_data[key][-max_points+1:]
    
    # Add new data point
    sim_data['timestamps'].append(current_time)
    sim_data['total_power'].append(total_power)
    sim_data['renewable_power'].append(renewable_power)
    sim_data['grid_power'].append(grid_power)
    sim_data['costs'].append(current_cost)
    sim_data['active_appliances'].append(active_appliances)

def calculate_slot_cost(power_w, slot):
    """Calculate cost for a specific time slot."""
    if slot < len(st.session_state.pricing_profile):
        price_per_kwh = st.session_state.pricing_profile[slot]
        power_kwh = (power_w / 1000.0) * 0.25  # 15-minute slot
        return price_per_kwh * power_kwh
    return 0.0

def start_simulation():
    """Start the real-time simulation."""
    st.session_state.simulation_running = True
    st.session_state.last_simulation_time = time.time()
    st.success("🚀 Simulation started! Time will progress automatically.")

def stop_simulation():
    """Stop the real-time simulation."""
    st.session_state.simulation_running = False
    st.info("⏸️ Simulation paused.")

def reset_simulation():
    """Reset simulation to beginning."""
    st.session_state.simulation_running = False
    st.session_state.current_slot = 0
    st.session_state.simulation_data = {
        'timestamps': [],
        'total_power': [],
        'renewable_power': [],
        'grid_power': [],
        'costs': [],
        'active_appliances': []
    }
    st.session_state.battery_soc = 0.5
    st.session_state.battery_power = 0.0
    st.success("🔄 Simulation reset to start.")


# ---------------- Hardware Interface Integration ----------------
def initialize_hardware():
    """Initialize hardware interface with auto-detection."""
    if not hardware_available:
        st.info("Hardware interface not available - using simulated mode")
        return False
    
    try:
        # Initialize hardware interface
        if 'hardware_interface' not in st.session_state:
            st.session_state.hardware_interface = HardwareInterface(mode="auto")
        
        # Connect to hardware
        if st.session_state.hardware_interface.connect():
            st.session_state.hardware_connected = True
            mode = st.session_state.hardware_interface.mode
            st.success(f"✓ Hardware connected via {mode.upper()}")
            
            # Start monitoring thread if not already running
            if 'hardware_monitor_thread' not in st.session_state:
                monitor_thread = threading.Thread(
                    target=hardware_monitoring_loop, 
                    daemon=True
                )
                monitor_thread.start()
                st.session_state.hardware_monitor_thread = monitor_thread
            
            return True
        else:
            st.error("✗ Failed to connect to hardware")
            return False
            
    except Exception as e:
        st.error(f"Hardware initialization failed: {str(e)}")
        return False


def hardware_monitoring_loop():
    """Background thread for hardware monitoring."""
    while True:
        try:
            if hasattr(st.session_state, 'hardware_interface') and st.session_state.hardware_interface.connected:
                # Update hardware status in session state
                st.session_state.hardware_status = st.session_state.hardware_interface.get_system_status()
                st.session_state.hardware_sensors = st.session_state.hardware_interface.get_sensor_data()
                st.session_state.hardware_appliances = st.session_state.hardware_interface.get_appliance_status()
            
            time.sleep(1)  # Update every second
        except Exception as e:
            print(f"Hardware monitoring error: {e}")
            time.sleep(5)


def cleanup_hardware():
    """Clean up hardware interface."""
    try:
        if hasattr(st.session_state, 'hardware_interface'):
            st.session_state.hardware_interface.disconnect()
            st.session_state.hardware_connected = False
    except Exception as e:
        st.warning(f"Hardware cleanup warning: {str(e)}")


def set_appliance_power_hw(appliance_name: str, power_percent: float, is_on: bool = True):
    """Set appliance power using hardware interface.
    
    Args:
        appliance_name: Name of appliance
        power_percent: Power level (0-100%)
        is_on: Whether appliance should be on
    """
    if not st.session_state.get('hardware_connected', False):
        return  # Hardware not connected
    
    try:
        if hasattr(st.session_state, 'hardware_interface'):
            if is_on:
                actual_power = max(0.0, min(100.0, power_percent))
                st.session_state.hardware_interface.set_appliance_power(appliance_name, actual_power)
            else:
                st.session_state.hardware_interface.set_appliance_power(appliance_name, 0.0)
                
    except Exception as e:
        st.error(f"Failed to set power for {appliance_name}: {str(e)}")


# ---------------- Legacy GPIO PWM Controls (for compatibility) ----------------
def initialize_gpio_pwm():
    """Initialize GPIO PWM objects for appliance control (legacy function)."""
    # Use new hardware interface instead
    return initialize_hardware()


def cleanup_gpio_pwm():
    """Clean up GPIO PWM objects (legacy function)."""
    cleanup_hardware()


def set_appliance_pwm(appliance_name: str, duty_percent: float, is_on: bool = True):
    """Set PWM duty cycle for an appliance (legacy function).
    
    Args:
        appliance_name: Name of appliance
        duty_percent: PWM duty cycle (0-100%)
        is_on: Whether appliance should be on
    """
    # Use new hardware interface instead
    set_appliance_power_hw(appliance_name, duty_percent, is_on)


# ---------------- Remote Pi Integration via SSH ----------------
def get_remote_pi_metrics(host: str, username: str, password: str = None) -> dict:
    """Get Pi metrics from remote host via SSH."""
    if not ssh_available:
        return {'error': 'SSH not available (install paramiko)'}
    
    if not host or not username:
        return {'error': 'Host and username required'}
    
    try:
        # Create SSH client
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        # Connect (prefer key-based auth, fallback to password)
        try:
            ssh.connect(host, username=username, password=password, timeout=5)
        except paramiko.AuthenticationException:
            return {'error': 'Authentication failed'}
        except Exception as e:
            return {'error': f'Connection failed: {str(e)}'}
        
        # Execute commands to get system metrics
        commands = {
            'cpu': "top -bn1 | grep 'Cpu(s)' | awk '{print $2}' | awk -F'%' '{print $1}'",
            'memory': "free | grep Mem | awk '{printf \"%.1f\", $3/$2 * 100.0}'",
            'disk': "df -h / | awk 'NR==2{printf \"%s\", $5}' | sed 's/%//'",
            'temp': "cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo '0'",
            'uptime': "cat /proc/uptime | awk '{print $1}'",
            'hostname': "hostname"
        }
        
        metrics = {'mode': 'remote', 'host': host}
        
        for metric, cmd in commands.items():
            try:
                stdin, stdout, stderr = ssh.exec_command(cmd)
                result = stdout.read().decode().strip()
                
                if metric == 'cpu':
                    metrics['cpu_percent'] = float(result) if result else 0.0
                elif metric == 'memory':
                    metrics['mem_percent'] = float(result) if result else 0.0
                elif metric == 'disk':
                    metrics['disk_percent'] = float(result) if result else 0.0
                elif metric == 'temp':
                    # Convert millidegrees to Celsius
                    temp_raw = int(result) if result and result != '0' else 0
                    metrics['cpu_temp'] = temp_raw / 1000.0 if temp_raw > 0 else None
                elif metric == 'uptime':
                    metrics['uptime'] = float(result) if result else 0.0
                elif metric == 'hostname':
                    metrics['hostname'] = result if result else host
                    
            except Exception as e:
                metrics[f'{metric}_error'] = str(e)
        
        ssh.close()
        return metrics
        
    except Exception as e:
        return {'error': f'SSH error: {str(e)}'}


def get_pi_metrics():
    """Return Raspberry Pi / device metrics depending on mode.
    Enhanced with GPIO status and remote SSH support.
    """
    mode = st.session_state.get('pi_mode', 'simulated')

    if mode == 'local' and psutil is not None:
        try:
            cpu = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory().percent
            disk = psutil.disk_usage('/').percent
            uptime = time.time() - psutil.boot_time()
            
            # Temperature (Pi-specific)
            cpu_temp = None
            try:
                temps = psutil.sensors_temperatures()
                for k, v in temps.items():
                    if v:
                        cpu_temp = v[0].current
                        break
                        
                # Fallback: try Pi thermal zone
                if cpu_temp is None:
                    try:
                        with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
                            cpu_temp = int(f.read().strip()) / 1000.0
                    except:
                        pass
            except Exception:
                pass

            metrics = {
                'mode': 'local',
                'cpu_percent': cpu,
                'mem_percent': mem,
                'disk_percent': disk,
                'cpu_temp': cpu_temp,
                'uptime': uptime,
                'hostname': platform.node(),
                'gpio_available': gpio_available,
                'gpio_enabled': st.session_state.get('gpio_enabled', False)
            }
            
            return metrics
            
        except Exception:
            # fallback to simulated
            mode = 'simulated'

    if mode == 'remote':
        host = st.session_state.get('pi_remote_host', '')
        username = st.session_state.get('pi_ssh_user', '')
        password = st.session_state.get('pi_ssh_pass', '')
        
        if host and username:
            return get_remote_pi_metrics(host, username, password)
        else:
            return {
                'mode': 'remote',
                'hostname': host or 'remote-pi',
                'note': 'Enter host and username to connect'
            }

    # Simulated metrics
    return simulate_pi_metrics()


def show_hardware_visualization(dashboard_state):
    """Display interactive hardware circuit visualization with ESP32/Raspberry Pi simulation."""
    
    st.subheader("🔌 Live Hardware Circuit Visualization")
    st.markdown("**Real-time ESP32 & Raspberry Pi Circuit Simulation**")
    
    # Hardware connection status
    hardware_connected = st.session_state.get('hardware_connected', False)
    hardware_mode = "MOCK"
    if hasattr(st.session_state, 'hardware_interface'):
        hardware_mode = getattr(st.session_state.hardware_interface, 'mode', 'MOCK').upper()
    
    # Status indicator
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        if hardware_connected:
            st.success(f"🟢 Hardware Connected ({hardware_mode})")
        else:
            st.error("🔴 Hardware Disconnected")
    
    with col2:
        if hardware_connected:
            total_power = sum(info.get('current_power', 0) for info in st.session_state.get('hardware_appliances', {}).values())
            st.metric("Total Power", f"{total_power:.1f}W")
        else:
            st.metric("Total Power", "0.0W")
    
    with col3:
        if st.button("🔄 Refresh"):
            st.rerun()
    
    st.divider()
    
    # Hardware circuit diagram
    st.subheader("🎛️ ESP32 Circuit Board")
    
    # Create visual circuit representation
    circuit_col1, circuit_col2 = st.columns([3, 2])
    
    with circuit_col1:
        # ESP32 pinout visualization
        st.markdown("### 📌 ESP32 Pin Configuration")
        
        # Get current appliance states
        appliance_states = st.session_state.get('hardware_appliances', {})
        if not appliance_states and hardware_connected:
            # Get from hardware interface
            if hasattr(st.session_state, 'hardware_interface'):
                appliance_states = st.session_state.hardware_interface.get_appliance_status()
        
        # Appliance pin mapping with visual indicators
        pin_mapping = {
            'FRIDGE': {'pin': 2, 'color': '🔵', 'icon': '❄️'},
            'TV': {'pin': 4, 'color': '🟢', 'icon': '📺'},
            'WASHING_MACHINE': {'pin': 5, 'color': '🟡', 'icon': '🧺'},
            'FAN': {'pin': 18, 'color': '🟣', 'icon': '🌀'},
            'MOBILE_CHARGER': {'pin': 19, 'color': '🟠', 'icon': '🔋'},
            'LIGHT': {'pin': 21, 'color': '🔴', 'icon': '💡'}
        }
        
        # Create circuit board visualization
        circuit_html = """
        <div style="background: linear-gradient(45deg, #1e3c72, #2a5298); padding: 20px; border-radius: 15px; margin: 10px 0;">
            <h4 style="color: white; text-align: center; margin-bottom: 20px;">🔧 ESP32 DevKit Circuit Board</h4>
            <div style="background: #2d2d2d; padding: 15px; border-radius: 10px; font-family: monospace;">
        """
        
        for appliance, config in pin_mapping.items():
            pin = config['pin']
            icon = config['icon']
            color = config['color']
            
            # Get appliance state
            is_active = appliance in appliance_states and appliance_states[appliance].get('is_active', False)
            power_percent = appliance_states.get(appliance, {}).get('power_percent', 0)
            current_power = appliance_states.get(appliance, {}).get('current_power', 0)
            
            # Visual indicator
            status_color = "#00ff00" if is_active else "#666666"
            pulse = "animation: pulse 2s infinite;" if is_active else ""
            
            circuit_html += f"""
                <div style="display: flex; align-items: center; margin: 8px 0; padding: 10px; background: {'#1a4a3a' if is_active else '#333'}; border-radius: 8px; border-left: 4px solid {status_color}; {pulse}">
                    <div style="width: 40px; text-align: center; font-size: 18px;">{icon}</div>
                    <div style="flex: 1; color: white;">
                        <strong>GPIO {pin:2d}</strong> - {appliance.replace('_', ' ')}
                    </div>
                    <div style="text-align: right; color: {status_color}; font-weight: bold;">
                        {"ON" if is_active else "OFF"} {f"({power_percent:.0f}%)" if is_active else ""}
                    </div>
                </div>
            """
        
        circuit_html += """
            </div>
            <style>
                @keyframes pulse {
                    0% { opacity: 1; }
                    50% { opacity: 0.7; }
                    100% { opacity: 1; }
                }
            </style>
        </div>
        """
        
        st.markdown(circuit_html, unsafe_allow_html=True)
    
    with circuit_col2:
        # Real-time controls
        st.markdown("### 🎮 Hardware Controls")
        
        # Quick control buttons
        if hardware_connected:
            st.markdown("**Quick Actions:**")
            
            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("💡 All Lights ON", key="lights_on"):
                    if hasattr(st.session_state, 'hardware_interface'):
                        st.session_state.hardware_interface.set_appliance_power("LIGHT", 100)
                        time.sleep(0.1)
                        st.rerun()
                
                if st.button("🌀 Fan 75%", key="fan_75"):
                    if hasattr(st.session_state, 'hardware_interface'):
                        st.session_state.hardware_interface.set_appliance_power("FAN", 75)
                        time.sleep(0.1)
                        st.rerun()
            
            with col_b:
                if st.button("📺 TV ON", key="tv_on"):
                    if hasattr(st.session_state, 'hardware_interface'):
                        st.session_state.hardware_interface.set_appliance_power("TV", 100)
                        time.sleep(0.1)
                        st.rerun()
                
                if st.button("🛑 EMERGENCY STOP", key="emergency", type="secondary"):
                    if hasattr(st.session_state, 'hardware_interface'):
                        st.session_state.hardware_interface.reset_all_appliances()
                        time.sleep(0.1)
                        st.rerun()
        
        # Hardware sensors display
        st.markdown("### 📊 Environmental Sensors")
        
        sensors = st.session_state.get('hardware_sensors', {})
        if sensors:
            # Temperature gauge
            temp = sensors.get('temperature', 25)
            st.metric("🌡️ Temperature", f"{temp:.1f}°C", delta=f"{temp-25:.1f}")
            
            # Humidity gauge  
            humidity = sensors.get('humidity', 50)
            st.metric("💧 Humidity", f"{humidity:.1f}%", delta=f"{humidity-50:.1f}")
            
            # Voltage
            voltage = sensors.get('voltage', 230)
            st.metric("⚡ Voltage", f"{voltage:.1f}V", delta=f"{voltage-230:.1f}")
            
            # Current
            current = sensors.get('current', 0)
            st.metric("🔌 Current", f"{current:.2f}A", delta=f"{current:.2f}")
        else:
            st.info("Connect hardware to see sensor data")
    
    st.divider()
    
    # Live power consumption chart
    st.subheader("⚡ Real-time Power Consumption")
    
    if appliance_states:
        # Create power consumption chart
        appliances = []
        powers = []
        colors = []
        
        for appliance, config in pin_mapping.items():
            state = appliance_states.get(appliance, {})
            power = state.get('current_power', 0)
            appliances.append(f"{config['icon']} {appliance.replace('_', ' ')}")
            powers.append(power)
            
            # Color based on power level
            if power == 0:
                colors.append('#666666')
            elif power < 50:
                colors.append('#ffeb3b')  # Yellow
            elif power < 100:
                colors.append('#ff9800')  # Orange
            else:
                colors.append('#f44336')  # Red
        
        # Bar chart
        fig = go.Figure(data=[
            go.Bar(
                x=appliances,
                y=powers,
                marker_color=colors,
                text=[f"{p:.1f}W" for p in powers],
                textposition='auto'
            )
        ])
        
        fig.update_layout(
            title="Live Appliance Power Consumption",
            xaxis_title="Appliances",
            yaxis_title="Power (W)",
            height=400,
            showlegend=False,
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='rgba(0,0,0,0)'
        )
        
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No appliance data available. Connect hardware to see live consumption.")
    
    # Wokwi Integration Section
    st.divider()
    st.subheader("🎯 Wokwi Online Simulation")
    
    wokwi_col1, wokwi_col2 = st.columns([2, 1])
    
    with wokwi_col1:
        st.markdown("""
        **🚀 Try the Live Circuit Simulation:**
        
        1. **Visit Wokwi**: [wokwi.com](https://wokwi.com) 
        2. **Create ESP32 Project**: New Project → ESP32
        3. **Copy Firmware**: Use code from `wokwi/esp32_smart_home.ino`
        4. **Load Diagram**: Import `wokwi/esp32_diagram.json`
        5. **Run Simulation**: Click ▶️ Play button
        6. **Watch LEDs**: See appliances turn on/off in real-time!
        
        **✨ What You'll See:**
        - 6 LED indicators for each appliance
        - LCD display showing power consumption
        - Temperature/humidity sensors
        - Interactive buttons for manual control
        """)
    
    with wokwi_col2:
        st.markdown("### 🛠️ PlatformIO Setup")
        st.code("""
# Install PlatformIO
pip install platformio

# Create project  
mkdir esp32_smart_home
cd esp32_smart_home
pio project init --board esp32dev

# Build & Upload
pio run --target upload

# Monitor serial
pio device monitor
        """, language="bash")
        
        if st.button("📋 Copy Wokwi Code", key="copy_wokwi"):
            st.success("✅ Code copied! Paste in Wokwi editor")
    
    # Real hardware status
    if hardware_connected:
        st.divider()
        st.subheader("🔧 Hardware Communication Log")
        
        # Show recent hardware activity
        with st.expander("📡 Communication Details", expanded=False):
            hw_status = st.session_state.get('hardware_status', {})
            
            st.json({
                "connection_mode": hardware_mode,
                "uptime": hw_status.get('uptime', 0),
                "system_active": hw_status.get('systemActive', False),
                "total_power": hw_status.get('totalPower', 0),
                "appliance_count": len(appliance_states),
                "sensor_readings": sensors
            })


if __name__ == "__main__":
    main()