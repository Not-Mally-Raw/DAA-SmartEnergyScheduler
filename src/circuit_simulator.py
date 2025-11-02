"""
🔥 ULTIMATE CIRCUIT SIMULATOR 🔥
Interactive HTML5 Canvas-based circuit visualization with real-time ML integration
"""

import streamlit as st
import json
import numpy as np
from datetime import datetime
import time

class InteractiveCircuitSimulator:
    def __init__(self):
        self.appliances = {
            'washer': {'x': 150, 'y': 200, 'color': '#FF6B6B', 'power': 2.5, 'status': False},
            'dryer': {'x': 300, 'y': 200, 'color': '#4ECDC4', 'power': 3.0, 'status': False},
            'dishwasher': {'x': 450, 'y': 200, 'color': '#45B7D1', 'power': 1.8, 'status': False},
            'ac': {'x': 600, 'y': 200, 'color': '#96CEB4', 'power': 4.0, 'status': False},
            'water_heater': {'x': 150, 'y': 350, 'color': '#FFEAA7', 'power': 2.8, 'status': False},
            'ev_charger': {'x': 300, 'y': 350, 'color': '#DDA0DD', 'power': 7.2, 'status': False}
        }
        
        self.grid_connection = {'x': 400, 'y': 100}
        self.smart_meter = {'x': 400, 'y': 150}
        
    def generate_html_simulator(self, ml_predictions=None):
        """Generate interactive HTML5 Canvas circuit simulator"""
        
        # Update appliance status from ML predictions
        if ml_predictions:
            for appliance, prediction in ml_predictions.items():
                if appliance in self.appliances:
                    self.appliances[appliance]['status'] = prediction.get('should_run', False)
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>🔥 Smart Grid Circuit Simulator</title>
            <style>
                body {{
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    margin: 0;
                    padding: 20px;
                    font-family: 'Arial', sans-serif;
                }}
                
                .simulator-container {{
                    background: rgba(255, 255, 255, 0.95);
                    border-radius: 20px;
                    padding: 20px;
                    box-shadow: 0 20px 40px rgba(0,0,0,0.1);
                    max-width: 900px;
                    margin: 0 auto;
                }}
                
                .title {{
                    text-align: center;
                    color: #2c3e50;
                    font-size: 2.5em;
                    margin-bottom: 20px;
                    text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
                }}
                
                #circuitCanvas {{
                    border: 3px solid #34495e;
                    border-radius: 15px;
                    background: #1a1a1a;
                    box-shadow: inset 0 0 50px rgba(0,0,0,0.5);
                    display: block;
                    margin: 0 auto;
                }}
                
                .control-panel {{
                    display: flex;
                    justify-content: space-around;
                    margin-top: 20px;
                    flex-wrap: wrap;
                }}
                
                .appliance-control {{
                    background: linear-gradient(45deg, #3498db, #2980b9);
                    border: none;
                    color: white;
                    padding: 12px 24px;
                    border-radius: 25px;
                    cursor: pointer;
                    margin: 5px;
                    font-weight: bold;
                    transition: all 0.3s ease;
                    box-shadow: 0 4px 15px rgba(52, 152, 219, 0.3);
                }}
                
                .appliance-control:hover {{
                    transform: translateY(-2px);
                    box-shadow: 0 6px 20px rgba(52, 152, 219, 0.4);
                }}
                
                .appliance-control.active {{
                    background: linear-gradient(45deg, #e74c3c, #c0392b);
                    animation: pulse 2s infinite;
                }}
                
                @keyframes pulse {{
                    0% {{ box-shadow: 0 0 0 0 rgba(231, 76, 60, 0.7); }}
                    70% {{ box-shadow: 0 0 0 10px rgba(231, 76, 60, 0); }}
                    100% {{ box-shadow: 0 0 0 0 rgba(231, 76, 60, 0); }}
                }}
                
                .power-display {{
                    background: #2c3e50;
                    color: #ecf0f1;
                    padding: 15px;
                    border-radius: 10px;
                    margin-top: 20px;
                    text-align: center;
                    font-size: 1.2em;
                }}
                
                .legend {{
                    display: flex;
                    justify-content: space-around;
                    margin-top: 15px;
                    font-size: 0.9em;
                }}
                
                .legend-item {{
                    display: flex;
                    align-items: center;
                }}
                
                .legend-color {{
                    width: 20px;
                    height: 20px;
                    border-radius: 50%;
                    margin-right: 8px;
                }}
            </style>
        </head>
        <body>
            <div class="simulator-container">
                <h1 class="title">⚡ Smart Grid Circuit Simulator ⚡</h1>
                
                <canvas id="circuitCanvas" width="800" height="500"></canvas>
                
                <div class="control-panel">
                    {self._generate_control_buttons()}
                </div>
                
                <div class="power-display">
                    <div id="totalPower">Total Power Consumption: <span id="powerValue">0.0</span> kW</div>
                    <div>Peak Demand Charge: $<span id="demandCost">0.00</span></div>
                    <div>Grid Stability: <span id="gridStability">100%</span></div>
                </div>
                
                <div class="legend">
                    <div class="legend-item">
                        <div class="legend-color" style="background: #00ff00;"></div>
                        <span>Active Appliance</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #ff4444;"></div>
                        <span>Inactive Appliance</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #ffff00;"></div>
                        <span>Power Flow</span>
                    </div>
                </div>
            </div>

            <script>
                {self._generate_javascript()}
            </script>
        </body>
        </html>
        """
        
        return html_content
    
    def _generate_control_buttons(self):
        """Generate HTML for appliance control buttons"""
        buttons = ""
        for appliance, props in self.appliances.items():
            active_class = "active" if props['status'] else ""
            buttons += f'''
                <button class="appliance-control {active_class}" 
                        onclick="toggleAppliance('{appliance}')"
                        id="btn_{appliance}">
                    {appliance.replace('_', ' ').title()} ({props['power']}kW)
                </button>
            '''
        return buttons
    
    def _generate_javascript(self):
        """Generate JavaScript for interactive circuit animation"""
        
        appliances_js = json.dumps(self.appliances)
        
        return f"""
        // Circuit simulator JavaScript
        const canvas = document.getElementById('circuitCanvas');
        const ctx = canvas.getContext('2d');
        
        let appliances = {appliances_js};
        let animationFrame = 0;
        let powerFlowParticles = [];
        
        // Grid connection points
        const grid = {json.dumps(self.grid_connection)};
        const meter = {json.dumps(self.smart_meter)};
        
        class PowerParticle {{
            constructor(startX, startY, endX, endY, color) {{
                this.x = startX;
                this.y = startY;
                this.targetX = endX;
                this.targetY = endY;
                this.color = color;
                this.speed = 0.05;
                this.life = 1.0;
            }}
            
            update() {{
                this.x += (this.targetX - this.x) * this.speed;
                this.y += (this.targetY - this.y) * this.speed;
                this.life -= 0.01;
                return this.life > 0;
            }}
            
            draw() {{
                ctx.save();
                ctx.globalAlpha = this.life;
                ctx.fillStyle = this.color;
                ctx.beginPath();
                ctx.arc(this.x, this.y, 4, 0, 2 * Math.PI);
                ctx.fill();
                ctx.restore();
            }}
        }}
        
        function drawCircuit() {{
            // Clear canvas with gradient background
            const gradient = ctx.createLinearGradient(0, 0, 800, 500);
            gradient.addColorStop(0, '#0f0f23');
            gradient.addColorStop(1, '#1a1a2e');
            ctx.fillStyle = gradient;
            ctx.fillRect(0, 0, 800, 500);
            
            // Draw grid connection
            drawGridConnection();
            
            // Draw smart meter
            drawSmartMeter();
            
            // Draw main power lines
            drawPowerLines();
            
            // Draw appliances
            drawAppliances();
            
            // Draw power flow animation
            updatePowerFlow();
            
            // Draw real-time data overlay
            drawDataOverlay();
        }}
        
        function drawGridConnection() {{
            // Grid connection symbol
            ctx.strokeStyle = '#00ff88';
            ctx.lineWidth = 4;
            ctx.beginPath();
            ctx.moveTo(grid.x - 30, grid.y);
            ctx.lineTo(grid.x + 30, grid.y);
            ctx.moveTo(grid.x - 20, grid.y - 10);
            ctx.lineTo(grid.x + 20, grid.y - 10);
            ctx.moveTo(grid.x - 10, grid.y - 20);
            ctx.lineTo(grid.x + 10, grid.y - 20);
            ctx.stroke();
            
            // Grid label
            ctx.fillStyle = '#00ff88';
            ctx.font = 'bold 14px Arial';
            ctx.textAlign = 'center';
            ctx.fillText('GRID', grid.x, grid.y - 30);
        }}
        
        function drawSmartMeter() {{
            // Smart meter box
            ctx.fillStyle = '#333';
            ctx.fillRect(meter.x - 25, meter.y - 15, 50, 30);
            ctx.strokeStyle = '#00aaff';
            ctx.lineWidth = 2;
            ctx.strokeRect(meter.x - 25, meter.y - 15, 50, 30);
            
            // Digital display simulation
            ctx.fillStyle = '#00ff00';
            ctx.font = '10px Arial';
            ctx.textAlign = 'center';
            ctx.fillText('METER', meter.x, meter.y + 5);
        }}
        
        function drawPowerLines() {{
            ctx.strokeStyle = '#ffff00';
            ctx.lineWidth = 3;
            
            // Main line from grid to meter
            ctx.beginPath();
            ctx.moveTo(grid.x, grid.y);
            ctx.lineTo(meter.x, meter.y);
            ctx.stroke();
            
            // Distribution lines to appliances
            Object.entries(appliances).forEach(([name, app]) => {{
                if (app.status) {{
                    ctx.beginPath();
                    ctx.moveTo(meter.x, meter.y);
                    ctx.lineTo(app.x, app.y);
                    ctx.stroke();
                    
                    // Add power flow particles
                    if (Math.random() < 0.3) {{
                        powerFlowParticles.push(
                            new PowerParticle(meter.x, meter.y, app.x, app.y, '#ffff00')
                        );
                    }}
                }}
            }});
        }}
        
        function drawAppliances() {{
            Object.entries(appliances).forEach(([name, app]) => {{
                // Appliance circle
                ctx.fillStyle = app.status ? '#00ff00' : '#ff4444';
                ctx.beginPath();
                ctx.arc(app.x, app.y, 25, 0, 2 * Math.PI);
                ctx.fill();
                
                // Appliance border with glow effect
                ctx.strokeStyle = app.color;
                ctx.lineWidth = app.status ? 4 : 2;
                ctx.shadowColor = app.status ? app.color : 'transparent';
                ctx.shadowBlur = app.status ? 15 : 0;
                ctx.stroke();
                ctx.shadowBlur = 0;
                
                // Appliance icon/text
                ctx.fillStyle = '#fff';
                ctx.font = 'bold 10px Arial';
                ctx.textAlign = 'center';
                const shortName = name.substring(0, 4).toUpperCase();
                ctx.fillText(shortName, app.x, app.y + 3);
                
                // Power consumption display
                if (app.status) {{
                    ctx.fillStyle = app.color;
                    ctx.font = '12px Arial';
                    ctx.fillText(`${{app.power}}kW`, app.x, app.y + 45);
                }}
                
                // Connection point
                ctx.fillStyle = '#fff';
                ctx.beginPath();
                ctx.arc(app.x, app.y - 25, 3, 0, 2 * Math.PI);
                ctx.fill();
            }});
        }}
        
        function updatePowerFlow() {{
            // Update and draw power particles
            powerFlowParticles = powerFlowParticles.filter(particle => {{
                particle.update();
                particle.draw();
                return particle.life > 0;
            }});
        }}
        
        function drawDataOverlay() {{
            // Real-time timestamp
            ctx.fillStyle = '#00aaff';
            ctx.font = '12px Arial';
            ctx.textAlign = 'left';
            const now = new Date();
            ctx.fillText(`Time: ${{now.toLocaleTimeString()}}`, 20, 30);
            
            // Animation frame counter
            ctx.fillText(`Frame: ${{animationFrame}}`, 20, 50);
            
            // Active appliances count
            const activeCount = Object.values(appliances).filter(app => app.status).length;
            ctx.fillText(`Active: ${{activeCount}}/6`, 20, 70);
        }}
        
        function toggleAppliance(applianceName) {{
            appliances[applianceName].status = !appliances[applianceName].status;
            
            // Update button appearance
            const button = document.getElementById(`btn_${{applianceName}}`);
            if (appliances[applianceName].status) {{
                button.classList.add('active');
            }} else {{
                button.classList.remove('active');
            }}
            
            updatePowerDisplay();
        }}
        
        function updatePowerDisplay() {{
            let totalPower = 0;
            Object.values(appliances).forEach(app => {{
                if (app.status) {{
                    totalPower += app.power;
                }}
            }});
            
            document.getElementById('powerValue').textContent = totalPower.toFixed(1);
            document.getElementById('demandCost').textContent = (totalPower * 0.15).toFixed(2);
            
            // Grid stability calculation
            const stability = Math.max(0, 100 - (totalPower - 10) * 5);
            document.getElementById('gridStability').textContent = Math.round(stability) + '%';
        }}
        
        // Initialize ML predictions from Python
        function updateFromMLPredictions(predictions) {{
            Object.entries(predictions).forEach(([appliance, data]) => {{
                if (appliances[appliance]) {{
                    appliances[appliance].status = data.should_run || false;
                    const button = document.getElementById(`btn_${{appliance}}`);
                    if (appliances[appliance].status) {{
                        button.classList.add('active');
                    }} else {{
                        button.classList.remove('active');
                    }}
                }}
            }});
            updatePowerDisplay();
        }}
        
        // Animation loop
        function animate() {{
            animationFrame++;
            drawCircuit();
            requestAnimationFrame(animate);
        }}
        
        // Start animation
        animate();
        updatePowerDisplay();
        
        // Simulate random power fluctuations
        setInterval(() => {{
            Object.values(appliances).forEach(app => {{
                if (app.status) {{
                    // Add small random variations to power consumption
                    const variation = (Math.random() - 0.5) * 0.2;
                    app.power = Math.max(0.1, app.power + variation);
                }}
            }});
            updatePowerDisplay();
        }}, 2000);
        """

def create_advanced_circuit_page():
    """Create the advanced circuit simulation page in Streamlit"""
    
    st.set_page_config(
        page_title="🔥 Ultimate Circuit Simulator",
        page_icon="⚡",
        layout="wide"
    )
    
    st.markdown("""
    <style>
        .main-header {
            background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
            padding: 2rem;
            border-radius: 15px;
            color: white;
            text-align: center;
            margin-bottom: 2rem;
        }
        
        .feature-box {
            background: #f8f9fa;
            padding: 1rem;
            border-radius: 10px;
            border-left: 5px solid #667eea;
            margin: 1rem 0;
        }
    </style>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="main-header">
        <h1>🔥 ULTIMATE CIRCUIT SIMULATOR 🔥</h1>
        <p>Interactive HTML5 Canvas Circuit Visualization with Real-Time ML Integration</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Create simulator instance
    simulator = InteractiveCircuitSimulator()
    
    # Sidebar controls
    with st.sidebar:
        st.header("🎛️ ML Control Panel")
        
        # Simulate ML predictions
        st.subheader("Manual Override")
        washer_status = st.checkbox("Washer", value=False)
        dryer_status = st.checkbox("Dryer", value=False)
        dishwasher_status = st.checkbox("Dishwasher", value=False)
        ac_status = st.checkbox("Air Conditioner", value=False)
        water_heater_status = st.checkbox("Water Heater", value=False)
        ev_charger_status = st.checkbox("EV Charger", value=False)
        
        ml_predictions = {
            'washer': {'should_run': washer_status},
            'dryer': {'should_run': dryer_status},
            'dishwasher': {'should_run': dishwasher_status},
            'ac': {'should_run': ac_status},
            'water_heater': {'should_run': water_heater_status},
            'ev_charger': {'should_run': ev_charger_status}
        }
        
        # Auto ML simulation
        if st.button("🤖 Run ML Auto-Schedule"):
            # Simulate ML predictions
            np.random.seed(int(time.time()) % 100)
            for appliance in ml_predictions.keys():
                ml_predictions[appliance]['should_run'] = np.random.choice([True, False], p=[0.4, 0.6])
            st.experimental_rerun()
    
    # Main circuit display
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.subheader("🔌 Interactive Circuit Board")
        
        # Generate and display the circuit simulator
        html_content = simulator.generate_html_simulator(ml_predictions)
        
        # Display the interactive circuit
        st.components.v1.html(html_content, height=800, scrolling=False)
    
    with col2:
        st.subheader("📊 System Analytics")
        
        # Calculate metrics
        active_appliances = sum(1 for pred in ml_predictions.values() if pred['should_run'])
        total_power = sum(simulator.appliances[app]['power'] for app, pred in ml_predictions.items() if pred['should_run'])
        
        # Display metrics
        st.metric("Active Appliances", f"{active_appliances}/6")
        st.metric("Total Power", f"{total_power:.1f} kW")
        st.metric("Estimated Cost", f"${total_power * 0.15:.2f}/hour")
        st.metric("Grid Stability", f"{max(0, 100 - (total_power - 10) * 5):.0f}%")
        
        # Power breakdown
        st.subheader("⚡ Power Breakdown")
        for appliance, pred in ml_predictions.items():
            if pred['should_run']:
                power = simulator.appliances[appliance]['power']
                st.write(f"• {appliance.replace('_', ' ').title()}: {power} kW")
        
        # Features list
        st.subheader("🚀 Features")
        st.markdown("""
        <div class="feature-box">
        ✅ Real-time circuit animation<br>
        ✅ Interactive appliance control<br>
        ✅ Power flow visualization<br>
        ✅ ML prediction integration<br>
        ✅ Live power consumption<br>
        ✅ Grid stability monitoring<br>
        ✅ Professional circuit design<br>
        ✅ Particle effect animations
        </div>
        """, unsafe_allow_html=True)

if __name__ == "__main__":
    create_advanced_circuit_page()