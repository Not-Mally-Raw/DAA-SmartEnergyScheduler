"""
🎨 MATPLOTLIB LIVE CIRCUIT ANIMATOR 🎨
Real-time animated circuit diagrams with ML prediction overlays
"""

import matplotlib.pyplot as plt
import matplotlib.animation as animation
import matplotlib.patches as patches
import numpy as np
from datetime import datetime
import threading
import queue
import time
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch
from matplotlib.lines import Line2D

class LiveCircuitAnimator:
    def __init__(self):
        """Initialize the live circuit animator"""
        self.fig, self.ax = plt.subplots(figsize=(16, 10))
        self.fig.patch.set_facecolor('#0a0a0a')
        self.ax.set_facecolor('#111111')
        
        # Circuit layout coordinates
        self.grid_pos = (0.5, 0.9)
        self.meter_pos = (0.5, 0.7)
        
        # Appliance positions (normalized coordinates)
        self.appliances = {
            'washer': {'pos': (0.2, 0.4), 'power': 2.5, 'status': False, 'color': '#FF6B6B'},
            'dryer': {'pos': (0.4, 0.4), 'power': 3.0, 'status': False, 'color': '#4ECDC4'},
            'dishwasher': {'pos': (0.6, 0.4), 'power': 1.8, 'status': False, 'color': '#45B7D1'},
            'ac': {'pos': (0.8, 0.4), 'power': 4.0, 'status': False, 'color': '#96CEB4'},
            'water_heater': {'pos': (0.3, 0.2), 'power': 2.8, 'status': False, 'color': '#FFEAA7'},
            'ev_charger': {'pos': (0.7, 0.2), 'power': 7.2, 'status': False, 'color': '#DDA0DD'}
        }
        
        # Animation data
        self.power_particles = []
        self.time_data = []
        self.power_data = []
        self.cost_data = []
        self.ml_predictions = {}
        
        # Setup plot
        self.setup_plot()
        
        # Animation control
        self.animation = None
        self.frame_count = 0
        
    def setup_plot(self):
        """Setup the matplotlib plot styling"""
        self.ax.set_xlim(0, 1)
        self.ax.set_ylim(0, 1)
        self.ax.set_aspect('equal')
        
        # Remove axes
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        
        # Style
        self.ax.spines['top'].set_visible(False)
        self.ax.spines['right'].set_visible(False)
        self.ax.spines['bottom'].set_visible(False)
        self.ax.spines['left'].set_visible(False)
        
        # Title
        self.fig.suptitle('🎨 LIVE SMART GRID CIRCUIT ANIMATOR 🎨', 
                         fontsize=20, color='#00ff88', fontweight='bold', y=0.95)
    
    class PowerParticle:
        def __init__(self, start_pos, end_pos, color='#ffff00', speed=0.02):
            self.x = start_pos[0]
            self.y = start_pos[1]
            self.target_x = end_pos[0]
            self.target_y = end_pos[1]
            self.color = color
            self.speed = speed
            self.life = 1.0
            self.size = np.random.uniform(3, 8)
            
        def update(self):
            # Move towards target
            dx = self.target_x - self.x
            dy = self.target_y - self.y
            self.x += dx * self.speed
            self.y += dy * self.speed
            
            # Decrease life
            self.life -= 0.015
            
            return self.life > 0
    
    def draw_grid_connection(self):
        """Draw the main grid connection"""
        x, y = self.grid_pos
        
        # Grid symbol
        grid_symbol = Rectangle((x-0.05, y-0.03), 0.1, 0.06, 
                               facecolor='#00ff88', edgecolor='#00aa55', linewidth=2)
        self.ax.add_patch(grid_symbol)
        
        # Grid lines (power lines coming from utility)
        for i in range(3):
            line_y = y + 0.05 + i * 0.01
            self.ax.plot([x-0.08, x+0.08], [line_y, line_y], 
                        color='#00ff88', linewidth=3, alpha=0.8)
        
        # Label
        self.ax.text(x, y+0.08, 'UTILITY GRID', ha='center', va='bottom',
                    fontsize=12, color='#00ff88', fontweight='bold')
        
        # Power rating
        self.ax.text(x, y-0.08, '240V / 200A', ha='center', va='top',
                    fontsize=10, color='#00aa55')
    
    def draw_smart_meter(self):
        """Draw the smart meter with digital display"""
        x, y = self.meter_pos
        
        # Meter box
        meter_box = FancyBboxPatch((x-0.06, y-0.04), 0.12, 0.08,
                                  boxstyle="round,pad=0.01",
                                  facecolor='#333333', edgecolor='#00aaff', linewidth=2)
        self.ax.add_patch(meter_box)
        
        # Digital display
        display = Rectangle((x-0.04, y-0.02), 0.08, 0.04,
                           facecolor='#001100', edgecolor='#00ff00')
        self.ax.add_patch(display)
        
        # Calculate total power
        total_power = sum(app['power'] for app in self.appliances.values() if app['status'])
        
        # Display text
        self.ax.text(x, y, f'{total_power:.1f}kW', ha='center', va='center',
                    fontsize=8, color='#00ff00', fontfamily='monospace', fontweight='bold')
        
        # Meter label
        self.ax.text(x, y+0.06, 'SMART METER', ha='center', va='bottom',
                    fontsize=10, color='#00aaff', fontweight='bold')
        
        # Connection lines from grid
        self.ax.plot([self.grid_pos[0], x], [self.grid_pos[1]-0.03, y+0.04],
                    color='#ffff00', linewidth=4, alpha=0.8)
    
    def draw_appliances(self):
        """Draw all appliances with status indicators"""
        for name, app in self.appliances.items():
            x, y = app['pos']
            
            # Appliance circle
            color = app['color'] if app['status'] else '#444444'
            alpha = 1.0 if app['status'] else 0.3
            
            # Main appliance circle
            appliance_circle = Circle((x, y), 0.05, facecolor=color, 
                                    edgecolor='white', linewidth=2, alpha=alpha)
            self.ax.add_patch(appliance_circle)
            
            # Status LED
            led_color = '#00ff00' if app['status'] else '#ff0000'
            led = Circle((x+0.04, y+0.04), 0.008, facecolor=led_color, alpha=0.9)
            self.ax.add_patch(led)
            
            # Appliance name
            display_name = name.replace('_', '\n').upper()
            self.ax.text(x, y, display_name, ha='center', va='center',
                        fontsize=7, color='white', fontweight='bold')
            
            # Power consumption
            if app['status']:
                self.ax.text(x, y-0.08, f"{app['power']}kW", ha='center', va='top',
                           fontsize=8, color=app['color'], fontweight='bold')
            
            # Connection point
            connection_point = Circle((x, y+0.05), 0.005, facecolor='#ffff00')
            self.ax.add_patch(connection_point)
            
            # Power line to meter (if active)
            if app['status']:
                self.ax.plot([self.meter_pos[0], x], [self.meter_pos[1]-0.04, y+0.05],
                           color='#ffff00', linewidth=2, alpha=0.7, linestyle='--')
                
                # Add power particles
                if np.random.random() < 0.4:
                    particle = self.PowerParticle(self.meter_pos, (x, y+0.05), app['color'])
                    self.power_particles.append(particle)
    
    def draw_power_particles(self):
        """Draw and update power flow particles"""
        # Update particles
        active_particles = []
        for particle in self.power_particles:
            if particle.update():
                active_particles.append(particle)
                
                # Draw particle
                particle_circle = Circle((particle.x, particle.y), 
                                       particle.size/1000, 
                                       facecolor=particle.color, 
                                       alpha=particle.life)
                self.ax.add_patch(particle_circle)
        
        self.power_particles = active_particles
    
    def draw_ml_predictions(self):
        """Draw ML prediction overlay"""
        if not self.ml_predictions:
            return
            
        # ML prediction box
        ml_box = FancyBboxPatch((0.02, 0.85), 0.25, 0.12,
                               boxstyle="round,pad=0.01",
                               facecolor='#1a1a2e', edgecolor='#00aaff', 
                               linewidth=1, alpha=0.9)
        self.ax.add_patch(ml_box)
        
        # Title
        self.ax.text(0.03, 0.95, '🤖 ML PREDICTIONS', 
                    fontsize=10, color='#00aaff', fontweight='bold')
        
        # Predictions
        y_offset = 0.92
        for appliance, prediction in self.ml_predictions.items():
            if appliance in self.appliances:
                status = "ON" if prediction.get('should_run', False) else "OFF"
                confidence = prediction.get('confidence', 0.5)
                color = '#00ff00' if status == "ON" else '#ff4444'
                
                self.ax.text(0.03, y_offset, f"{appliance}: {status} ({confidence:.0%})",
                           fontsize=8, color=color)
                y_offset -= 0.02
    
    def draw_system_stats(self):
        """Draw real-time system statistics"""
        # Stats box
        stats_box = FancyBboxPatch((0.73, 0.85), 0.25, 0.12,
                                  boxstyle="round,pad=0.01",
                                  facecolor='#2c3e50', edgecolor='#ecf0f1', 
                                  linewidth=1, alpha=0.9)
        self.ax.add_patch(stats_box)
        
        # Calculate stats
        total_power = sum(app['power'] for app in self.appliances.values() if app['status'])
        active_count = sum(1 for app in self.appliances.values() if app['status'])
        cost_per_hour = total_power * 0.15
        grid_stability = max(0, 100 - (total_power - 10) * 5)
        
        # Display stats
        self.ax.text(0.74, 0.95, '📊 SYSTEM STATUS', 
                    fontsize=10, color='#ecf0f1', fontweight='bold')
        
        stats_text = [
            f"Active: {active_count}/6",
            f"Power: {total_power:.1f}kW",
            f"Cost: ${cost_per_hour:.2f}/h",
            f"Stability: {grid_stability:.0f}%"
        ]
        
        y_offset = 0.92
        for stat in stats_text:
            self.ax.text(0.74, y_offset, stat, fontsize=8, color='#ecf0f1')
            y_offset -= 0.02
    
    def draw_timestamp(self):
        """Draw current timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.ax.text(0.5, 0.02, f"⏰ {timestamp} | Frame: {self.frame_count}",
                    ha='center', fontsize=10, color='#888888')
    
    def update_frame(self, frame):
        """Update animation frame"""
        self.ax.clear()
        self.setup_plot()
        self.frame_count = frame
        
        # Draw all components
        self.draw_grid_connection()
        self.draw_smart_meter()
        self.draw_appliances()
        self.draw_power_particles()
        self.draw_ml_predictions()
        self.draw_system_stats()
        self.draw_timestamp()
        
        return self.ax.patches + self.ax.texts
    
    def update_appliance_status(self, appliance, status):
        """Update individual appliance status"""
        if appliance in self.appliances:
            self.appliances[appliance]['status'] = status
    
    def update_from_ml_predictions(self, predictions):
        """Update appliances from ML predictions"""
        self.ml_predictions = predictions
        for appliance, prediction in predictions.items():
            if appliance in self.appliances:
                self.appliances[appliance]['status'] = prediction.get('should_run', False)
    
    def start_animation(self, interval=100):
        """Start the live animation"""
        self.animation = animation.FuncAnimation(
            self.fig, self.update_frame, interval=interval, blit=False, cache_frame_data=False
        )
        return self.animation
    
    def save_circuit_diagram(self, filename='circuit_diagram.png'):
        """Save current circuit state as high-quality image"""
        # Update one frame for saving
        self.update_frame(0)
        
        # Save with high DPI
        self.fig.savefig(filename, dpi=300, bbox_inches='tight', 
                        facecolor='#0a0a0a', edgecolor='none')
        print(f"📸 Circuit diagram saved as {filename}")

def demo_live_circuit():
    """Demonstration of the live circuit animator"""
    print("🎨 Starting Live Circuit Animator Demo...")
    
    # Create animator
    animator = LiveCircuitAnimator()
    
    # Start animation
    anim = animator.start_animation(interval=50)
    
    # Simulate ML predictions and appliance changes
    def simulate_ml_updates():
        time.sleep(2)
        
        # Demo sequence
        demo_sequence = [
            ({'washer': {'should_run': True, 'confidence': 0.85}}, 'ML: Washer ON'),
            ({'dryer': {'should_run': True, 'confidence': 0.92}}, 'ML: Dryer ON'),
            ({'ac': {'should_run': True, 'confidence': 0.78}}, 'ML: AC ON'),
            ({'ev_charger': {'should_run': True, 'confidence': 0.95}}, 'ML: EV Charger ON'),
            ({}, 'ML: All OFF (Peak pricing)')
        ]
        
        for predictions, description in demo_sequence:
            print(f"📡 {description}")
            animator.update_from_ml_predictions(predictions)
            time.sleep(3)
    
    # Start ML simulation in background
    ml_thread = threading.Thread(target=simulate_ml_updates)
    ml_thread.daemon = True
    ml_thread.start()
    
    # Show plot
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    demo_live_circuit()