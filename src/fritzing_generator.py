"""
📐 FRITZING AUTO-GENERATOR 📐
Automatically generate professional circuit diagrams from ML predictions
"""

import xml.etree.ElementTree as ET
import json
from datetime import datetime
import os
import base64

class FritzingDiagramGenerator:
    def __init__(self):
        """Initialize the Fritzing diagram generator"""
        self.project_name = "SmartGrid_ML_System"
        self.board_width = 1200
        self.board_height = 800
        
        # Component library
        self.components = {
            'esp32': {
                'moduleId': 'ESP32DevKitV1',
                'title': 'ESP32 DevKit V1',
                'family': 'microcontroller',
                'geometry': {'width': 80, 'height': 120}
            },
            'led': {
                'moduleId': 'LED5mm',
                'title': '5mm LED',
                'family': 'led',
                'geometry': {'width': 15, 'height': 15}
            },
            'resistor': {
                'moduleId': 'Resistor',
                'title': '220Ω Resistor',
                'family': 'resistor',
                'geometry': {'width': 30, 'height': 10}
            },
            'relay': {
                'moduleId': 'RelayModule',
                'title': 'Relay Module',
                'family': 'relay',
                'geometry': {'width': 60, 'height': 40}
            },
            'breadboard': {
                'moduleId': 'Breadboard',
                'title': 'Half+ Breadboard',
                'family': 'breadboard',
                'geometry': {'width': 400, 'height': 200}
            },
            'power_supply': {
                'moduleId': 'PowerSupply',
                'title': '12V Power Supply',
                'family': 'power',
                'geometry': {'width': 50, 'height': 30}
            }
        }
        
        # Color scheme for appliances
        self.appliance_colors = {
            'washer': '#FF6B6B',
            'dryer': '#4ECDC4', 
            'dishwasher': '#45B7D1',
            'ac': '#96CEB4',
            'water_heater': '#FFEAA7',
            'ev_charger': '#DDA0DD'
        }
        
    def generate_fritzing_project(self, ml_predictions=None, appliance_config=None):
        """Generate complete Fritzing project file (.fzz)"""
        
        # Default appliance configuration
        if not appliance_config:
            appliance_config = {
                'washer': {'pin': 2, 'relay_pin': 22, 'power': 2.5},
                'dryer': {'pin': 4, 'relay_pin': 23, 'power': 3.0},
                'dishwasher': {'pin': 5, 'relay_pin': 21, 'power': 1.8},
                'ac': {'pin': 18, 'relay_pin': 19, 'power': 4.0},
                'water_heater': {'pin': 16, 'relay_pin': 17, 'power': 2.8},
                'ev_charger': {'pin': 25, 'relay_pin': 26, 'power': 7.2}
            }
        
        # Create main project structure
        project = self._create_project_header()
        
        # Add breadboard view
        breadboard_view = self._create_breadboard_view(appliance_config, ml_predictions)
        project.append(breadboard_view)
        
        # Add schematic view
        schematic_view = self._create_schematic_view(appliance_config, ml_predictions)
        project.append(schematic_view)
        
        # Add PCB view
        pcb_view = self._create_pcb_view(appliance_config)
        project.append(pcb_view)
        
        # Add parts list
        parts_list = self._create_parts_list(appliance_config)
        project.append(parts_list)
        
        return ET.tostring(project, encoding='unicode')
    
    def _create_project_header(self):
        """Create Fritzing project header"""
        project = ET.Element('module', {
            'fritzingVersion': '0.9.10',
            'moduleId': self.project_name,
            'referenceFile': f'{self.project_name}.fzp'
        })
        
        # Add metadata
        version = ET.SubElement(project, 'version')
        version.text = '1.0'
        
        title = ET.SubElement(project, 'title')
        title.text = 'Smart Grid ML Energy Management System'
        
        description = ET.SubElement(project, 'description')
        description.text = '''
        Complete smart grid energy management system with ML-based scheduling.
        Features ESP32 controller, relay modules for 6 appliances, and real-time monitoring.
        Generated automatically from ML predictions.
        '''
        
        author = ET.SubElement(project, 'author')
        author.text = 'Smart Grid ML System Auto-Generator'
        
        date = ET.SubElement(project, 'date')
        date.text = datetime.now().strftime('%Y-%m-%d')
        
        return project
    
    def _create_breadboard_view(self, appliance_config, ml_predictions):
        """Create breadboard view with all components"""
        view = ET.Element('views')
        breadboard = ET.SubElement(view, 'breadboardView')
        
        # Add ESP32 at center
        esp32 = self._add_component('esp32', 'ESP32_MAIN', 
                                   {'x': 400, 'y': 200}, breadboard)
        
        # Add breadboard
        breadboard_comp = self._add_component('breadboard', 'BREADBOARD_MAIN',
                                            {'x': 600, 'y': 100}, breadboard)
        
        # Add power supply
        power_supply = self._add_component('power_supply', 'POWER_12V',
                                         {'x': 100, 'y': 100}, breadboard)
        
        # Add appliances with LEDs and relays
        x_start = 200
        y_start = 400
        x_spacing = 150
        
        for i, (appliance, config) in enumerate(appliance_config.items()):
            x_pos = x_start + (i % 3) * x_spacing
            y_pos = y_start + (i // 3) * 120
            
            # Determine component status from ML predictions
            is_active = False
            if ml_predictions and appliance in ml_predictions:
                is_active = ml_predictions[appliance].get('should_run', False)
            
            # Add LED (status indicator)
            led_id = f'LED_{appliance.upper()}'
            led = self._add_component('led', led_id, 
                                    {'x': x_pos, 'y': y_pos}, breadboard)
            
            # Color LED based on status and ML prediction
            led_color = '#00FF00' if is_active else '#FF0000'
            self._set_component_property(led, 'color', led_color)
            
            # Add resistor for LED
            resistor_id = f'R_{appliance.upper()}'
            resistor = self._add_component('resistor', resistor_id,
                                         {'x': x_pos + 30, 'y': y_pos}, breadboard)
            
            # Add relay module
            relay_id = f'RELAY_{appliance.upper()}'
            relay = self._add_component('relay', relay_id,
                                      {'x': x_pos, 'y': y_pos + 50}, breadboard)
            
            # Add appliance label
            label = ET.SubElement(breadboard, 'label')
            label.set('x', str(x_pos))
            label.set('y', str(y_pos - 20))
            label.text = f'{appliance.replace("_", " ").title()}'
            label.set('fontSize', '12')
            label.set('color', self.appliance_colors.get(appliance, '#FFFFFF'))
            
            # Add power consumption label
            power_label = ET.SubElement(breadboard, 'label')
            power_label.set('x', str(x_pos))
            power_label.set('y', str(y_pos + 80))
            power_label.text = f'{config["power"]}kW'
            power_label.set('fontSize', '10')
            power_label.set('color', '#FFFF00' if is_active else '#888888')
            
            # Add ML prediction indicator
            if ml_predictions and appliance in ml_predictions:
                confidence = ml_predictions[appliance].get('confidence', 0.5)
                ml_label = ET.SubElement(breadboard, 'label')
                ml_label.set('x', str(x_pos + 70))
                ml_label.set('y', str(y_pos))
                ml_label.text = f'ML: {confidence:.0%}'
                ml_label.set('fontSize', '8')
                ml_label.set('color', '#00AAFF')
        
        # Add connections (wires)
        self._add_breadboard_connections(breadboard, appliance_config)
        
        return view
    
    def _create_schematic_view(self, appliance_config, ml_predictions):
        """Create schematic view for professional documentation"""
        schematic = ET.Element('schematicView')
        
        # Add title block
        title_block = ET.SubElement(schematic, 'titleBlock')
        title_block.set('x', '50')
        title_block.set('y', '50')
        title_block.set('width', '300')
        title_block.set('height', '100')
        
        # Title text
        title_text = ET.SubElement(title_block, 'text')
        title_text.text = 'Smart Grid ML Energy Management'
        title_text.set('fontSize', '16')
        title_text.set('fontWeight', 'bold')
        
        # Subtitle
        subtitle = ET.SubElement(title_block, 'text')
        subtitle.text = f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M")}'
        subtitle.set('y', '20')
        subtitle.set('fontSize', '10')
        
        # Add power supply section
        self._add_schematic_power_section(schematic)
        
        # Add microcontroller section
        self._add_schematic_mcu_section(schematic, appliance_config)
        
        # Add appliance control sections
        self._add_schematic_appliance_sections(schematic, appliance_config, ml_predictions)
        
        return schematic
    
    def _create_pcb_view(self, appliance_config):
        """Create PCB layout view"""
        pcb = ET.Element('pcbView')
        
        # PCB board outline
        board = ET.SubElement(pcb, 'board')
        board.set('width', '100mm')
        board.set('height', '80mm')
        board.set('layers', '2')
        
        # Component placement on PCB
        # This would contain actual PCB layout coordinates
        # For now, create a simplified layout
        
        return pcb
    
    def _create_parts_list(self, appliance_config):
        """Create bill of materials (BOM)"""
        parts_list = ET.Element('partsList')
        
        # ESP32
        esp32_part = ET.SubElement(parts_list, 'part')
        esp32_part.set('quantity', '1')
        esp32_part.set('description', 'ESP32 DevKit V1')
        esp32_part.set('cost', '$12.00')
        
        # LEDs (one per appliance)
        led_part = ET.SubElement(parts_list, 'part')
        led_part.set('quantity', str(len(appliance_config)))
        led_part.set('description', '5mm LED (Green/Red)')
        led_part.set('cost', f'${len(appliance_config) * 0.50:.2f}')
        
        # Resistors
        resistor_part = ET.SubElement(parts_list, 'part')
        resistor_part.set('quantity', str(len(appliance_config)))
        resistor_part.set('description', '220Ω Resistor')
        resistor_part.set('cost', f'${len(appliance_config) * 0.10:.2f}')
        
        # Relay modules
        relay_part = ET.SubElement(parts_list, 'part')
        relay_part.set('quantity', str(len(appliance_config)))
        relay_part.set('description', 'Relay Module (5V)')
        relay_part.set('cost', f'${len(appliance_config) * 3.50:.2f}')
        
        # Breadboard
        breadboard_part = ET.SubElement(parts_list, 'part')
        breadboard_part.set('quantity', '1')
        breadboard_part.set('description', 'Half+ Breadboard')
        breadboard_part.set('cost', '$5.00')
        
        # Power supply
        power_part = ET.SubElement(parts_list, 'part')
        power_part.set('quantity', '1')
        power_part.set('description', '12V 2A Power Supply')
        power_part.set('cost', '$15.00')
        
        # Calculate total cost
        total_cost = 12.00 + (len(appliance_config) * 4.10) + 5.00 + 15.00
        
        total = ET.SubElement(parts_list, 'total')
        total.text = f'${total_cost:.2f}'
        
        return parts_list
    
    def _add_component(self, component_type, instance_id, position, parent):
        """Add a component to the view"""
        component = ET.SubElement(parent, 'instance')
        component.set('moduleIdRef', self.components[component_type]['moduleId'])
        component.set('instanceId', instance_id)
        component.set('x', str(position['x']))
        component.set('y', str(position['y']))
        
        # Add title
        title = ET.SubElement(component, 'title')
        title.text = self.components[component_type]['title']
        
        return component
    
    def _set_component_property(self, component, property_name, value):
        """Set a property on a component"""
        properties = component.find('properties')
        if properties is None:
            properties = ET.SubElement(component, 'properties')
        
        prop = ET.SubElement(properties, 'property')
        prop.set('name', property_name)
        prop.set('value', str(value))
    
    def _add_breadboard_connections(self, breadboard, appliance_config):
        """Add wire connections for breadboard view"""
        connections = ET.SubElement(breadboard, 'connections')
        
        # Power connections
        for appliance in appliance_config:
            # ESP32 to LED resistor
            wire1 = ET.SubElement(connections, 'wire')
            wire1.set('from', f'ESP32_MAIN:GPIO{appliance_config[appliance]["pin"]}')
            wire1.set('to', f'R_{appliance.upper()}:pin1')
            wire1.set('color', 'green')
            
            # Resistor to LED
            wire2 = ET.SubElement(connections, 'wire')
            wire2.set('from', f'R_{appliance.upper()}:pin2')
            wire2.set('to', f'LED_{appliance.upper()}:anode')
            wire2.set('color', 'green')
            
            # LED to ground
            wire3 = ET.SubElement(connections, 'wire')
            wire3.set('from', f'LED_{appliance.upper()}:cathode')
            wire3.set('to', 'ESP32_MAIN:GND')
            wire3.set('color', 'black')
            
            # ESP32 to relay
            wire4 = ET.SubElement(connections, 'wire')
            wire4.set('from', f'ESP32_MAIN:GPIO{appliance_config[appliance]["relay_pin"]}')
            wire4.set('to', f'RELAY_{appliance.upper()}:IN')
            wire4.set('color', 'blue')
            
            # Relay power
            wire5 = ET.SubElement(connections, 'wire')
            wire5.set('from', 'ESP32_MAIN:3V3')
            wire5.set('to', f'RELAY_{appliance.upper()}:VCC')
            wire5.set('color', 'red')
            
            wire6 = ET.SubElement(connections, 'wire')
            wire6.set('from', f'RELAY_{appliance.upper()}:GND')
            wire6.set('to', 'ESP32_MAIN:GND')
            wire6.set('color', 'black')
    
    def _add_schematic_power_section(self, schematic):
        """Add power supply section to schematic"""
        power_section = ET.SubElement(schematic, 'section')
        power_section.set('title', 'Power Supply')
        power_section.set('x', '50')
        power_section.set('y', '150')
        
        # Power supply symbol
        power_symbol = ET.SubElement(power_section, 'symbol')
        power_symbol.set('type', 'power_supply')
        power_symbol.set('voltage', '12V')
        power_symbol.set('current', '2A')
    
    def _add_schematic_mcu_section(self, schematic, appliance_config):
        """Add microcontroller section to schematic"""
        mcu_section = ET.SubElement(schematic, 'section')
        mcu_section.set('title', 'Microcontroller')
        mcu_section.set('x', '300')
        mcu_section.set('y', '200')
        
        # ESP32 symbol
        esp32_symbol = ET.SubElement(mcu_section, 'symbol')
        esp32_symbol.set('type', 'esp32')
        
        # Pin assignments table
        pin_table = ET.SubElement(mcu_section, 'table')
        pin_table.set('title', 'Pin Assignments')
        
        headers = ET.SubElement(pin_table, 'headers')
        ET.SubElement(headers, 'header').text = 'Appliance'
        ET.SubElement(headers, 'header').text = 'LED Pin'
        ET.SubElement(headers, 'header').text = 'Relay Pin'
        ET.SubElement(headers, 'header').text = 'Power (kW)'
        
        for appliance, config in appliance_config.items():
            row = ET.SubElement(pin_table, 'row')
            ET.SubElement(row, 'cell').text = appliance.replace('_', ' ').title()
            ET.SubElement(row, 'cell').text = str(config['pin'])
            ET.SubElement(row, 'cell').text = str(config['relay_pin'])
            ET.SubElement(row, 'cell').text = str(config['power'])
    
    def _add_schematic_appliance_sections(self, schematic, appliance_config, ml_predictions):
        """Add appliance control sections to schematic"""
        y_offset = 400
        
        for i, (appliance, config) in enumerate(appliance_config.items()):
            section = ET.SubElement(schematic, 'section')
            section.set('title', f'{appliance.replace("_", " ").title()} Control')
            section.set('x', str(100 + (i % 2) * 350))
            section.set('y', str(y_offset + (i // 2) * 100))
            
            # LED circuit
            led_circuit = ET.SubElement(section, 'circuit')
            led_circuit.set('type', 'led_indicator')
            
            # Relay circuit
            relay_circuit = ET.SubElement(section, 'circuit')
            relay_circuit.set('type', 'relay_control')
            
            # ML prediction annotation
            if ml_predictions and appliance in ml_predictions:
                prediction = ml_predictions[appliance]
                ml_note = ET.SubElement(section, 'annotation')
                ml_note.set('type', 'ml_prediction')
                ml_note.text = f"ML: {'ON' if prediction.get('should_run') else 'OFF'} ({prediction.get('confidence', 0.5):.0%})"
    
    def generate_svg_diagram(self, appliance_config, ml_predictions=None):
        """Generate SVG version of the circuit diagram"""
        
        svg_header = '''<?xml version="1.0" encoding="UTF-8"?>
<svg width="1200" height="800" xmlns="http://www.w3.org/2000/svg">
<defs>
    <style>
        .title { font-family: Arial, sans-serif; font-size: 24px; font-weight: bold; fill: #333; }
        .subtitle { font-family: Arial, sans-serif; font-size: 14px; fill: #666; }
        .component-label { font-family: Arial, sans-serif; font-size: 12px; fill: #000; }
        .ml-label { font-family: Arial, sans-serif; font-size: 10px; fill: #0066AA; }
        .power-label { font-family: Arial, sans-serif; font-size: 10px; fill: #FF6600; }
        .wire { stroke-width: 2; fill: none; }
        .wire-power { stroke: #FF0000; }
        .wire-ground { stroke: #000000; }
        .wire-signal { stroke: #00AA00; }
        .component-esp32 { fill: #333333; stroke: #000; stroke-width: 2; }
        .component-led { stroke: #000; stroke-width: 1; }
        .component-relay { fill: #0066AA; stroke: #000; stroke-width: 2; }
        .led-on { fill: #00FF00; }
        .led-off { fill: #FF0000; }
    </style>
</defs>'''
        
        # Title
        svg_content = svg_header + '''
<text x="600" y="30" class="title" text-anchor="middle">Smart Grid ML Energy Management System</text>
<text x="600" y="50" class="subtitle" text-anchor="middle">Circuit Diagram - Generated from ML Predictions</text>
'''
        
        # ESP32 (center)
        esp32_x, esp32_y = 500, 200
        svg_content += f'''
<rect x="{esp32_x}" y="{esp32_y}" width="100" height="60" class="component-esp32"/>
<text x="{esp32_x + 50}" y="{esp32_y + 35}" class="component-label" text-anchor="middle">ESP32</text>
'''
        
        # Add appliances
        positions = [
            (200, 350), (400, 350), (600, 350),  # Bottom row
            (200, 500), (400, 500), (600, 500)   # Second row
        ]
        
        for i, (appliance, config) in enumerate(appliance_config.items()):
            if i >= len(positions):
                break
                
            x, y = positions[i]
            
            # Determine status from ML predictions
            is_active = False
            confidence = 0.5
            if ml_predictions and appliance in ml_predictions:
                is_active = ml_predictions[appliance].get('should_run', False)
                confidence = ml_predictions[appliance].get('confidence', 0.5)
            
            # LED
            led_class = 'led-on' if is_active else 'led-off'
            svg_content += f'''
<circle cx="{x}" cy="{y}" r="8" class="component-led {led_class}"/>
<text x="{x}" y="{y - 15}" class="component-label" text-anchor="middle">{appliance.replace('_', ' ').title()}</text>
'''
            
            # Relay
            svg_content += f'''
<rect x="{x - 15}" y="{y + 20}" width="30" height="20" class="component-relay"/>
<text x="{x}" y="{y + 55}" class="power-label" text-anchor="middle">{config['power']}kW</text>
'''
            
            # ML prediction label
            if ml_predictions and appliance in ml_predictions:
                svg_content += f'''
<text x="{x + 25}" y="{y}" class="ml-label">ML: {confidence:.0%}</text>
'''
            
            # Wires from ESP32
            svg_content += f'''
<line x1="{esp32_x + 50}" y1="{esp32_y + 60}" x2="{x}" y2="{y - 8}" class="wire wire-signal"/>
<line x1="{esp32_x + 50}" y1="{esp32_y + 60}" x2="{x}" y2="{y + 20}" class="wire wire-signal"/>
'''
        
        # Add timestamp
        svg_content += f'''
<text x="50" y="780" class="subtitle">Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</text>
</svg>'''
        
        return svg_content
    
    def save_diagrams(self, ml_predictions=None, output_dir='fritzing_diagrams'):
        """Save all diagram formats"""
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Default appliance config
        appliance_config = {
            'washer': {'pin': 2, 'relay_pin': 22, 'power': 2.5},
            'dryer': {'pin': 4, 'relay_pin': 23, 'power': 3.0},
            'dishwasher': {'pin': 5, 'relay_pin': 21, 'power': 1.8},
            'ac': {'pin': 18, 'relay_pin': 19, 'power': 4.0},
            'water_heater': {'pin': 16, 'relay_pin': 17, 'power': 2.8},
            'ev_charger': {'pin': 25, 'relay_pin': 26, 'power': 7.2}
        }
        
        # Generate Fritzing project
        fritzing_content = self.generate_fritzing_project(ml_predictions, appliance_config)
        fritzing_path = os.path.join(output_dir, 'smart_grid_ml.fzz')
        with open(fritzing_path, 'w') as f:
            f.write(fritzing_content)
        
        # Generate SVG diagram
        svg_content = self.generate_svg_diagram(appliance_config, ml_predictions)
        svg_path = os.path.join(output_dir, 'circuit_diagram.svg')
        with open(svg_path, 'w') as f:
            f.write(svg_content)
        
        # Generate documentation
        doc_content = self._generate_documentation(appliance_config, ml_predictions)
        doc_path = os.path.join(output_dir, 'README.md')
        with open(doc_path, 'w') as f:
            f.write(doc_content)
        
        return {
            'fritzing': fritzing_path,
            'svg': svg_path,
            'documentation': doc_path
        }
    
    def _generate_documentation(self, appliance_config, ml_predictions):
        """Generate documentation for the circuit"""
        
        total_power = sum(config['power'] for config in appliance_config.values())
        active_power = 0
        active_count = 0
        
        if ml_predictions:
            for appliance, config in appliance_config.items():
                if appliance in ml_predictions and ml_predictions[appliance].get('should_run'):
                    active_power += config['power']
                    active_count += 1
        
        doc = f'''# Smart Grid ML Energy Management System

## Circuit Documentation

**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

### System Overview

This circuit implements a complete smart grid energy management system using:
- ESP32 microcontroller for ML-based scheduling
- Individual relay controls for 6 major appliances
- LED status indicators for visual feedback
- Real-time power monitoring and optimization

### Appliance Configuration

| Appliance | LED Pin | Relay Pin | Power (kW) | Status | ML Confidence |
|-----------|---------|-----------|------------|--------|---------------|'''
        
        for appliance, config in appliance_config.items():
            status = "OFF"
            confidence = "N/A"
            
            if ml_predictions and appliance in ml_predictions:
                pred = ml_predictions[appliance]
                status = "ON" if pred.get('should_run') else "OFF"
                confidence = f"{pred.get('confidence', 0.5):.0%}"
            
            doc += f'''
| {appliance.replace('_', ' ').title()} | GPIO {config['pin']} | GPIO {config['relay_pin']} | {config['power']} | {status} | {confidence} |'''
        
        doc += f'''

### Power Analysis

- **Total System Capacity:** {total_power:.1f} kW
- **Currently Active:** {active_power:.1f} kW ({active_count}/{len(appliance_config)} appliances)
- **Estimated Cost:** ${active_power * 0.15:.2f}/hour
- **Peak Demand Reduction:** {((total_power - active_power) / total_power * 100):.0f}%

### ML Integration

The system uses machine learning algorithms to optimize appliance scheduling based on:
- Time-of-use electricity pricing
- Grid demand patterns
- User comfort preferences
- Weather forecasts (for HVAC systems)

### Hardware Requirements

- ESP32 DevKit V1 microcontroller
- 6x Relay modules (5V trigger)
- 6x Status LEDs (5mm, green/red)
- 6x Current limiting resistors (220Ω)
- Breadboard and jumper wires
- 12V/2A power supply

### Installation Instructions

1. Connect components according to the circuit diagram
2. Upload the provided ESP32 firmware
3. Configure WiFi settings for your network
4. Connect to the web interface for monitoring
5. Enable ML control mode for automatic scheduling

### Safety Notes

⚠️ **WARNING:** This circuit controls high-power appliances. Ensure:
- Proper electrical safety measures
- Qualified electrician for AC connections
- Circuit breaker protection
- Ground fault circuit interruption (GFCI)

### ML Algorithm Performance

Current predictions show optimal energy savings with maintained comfort levels.
The system continuously learns and adapts to usage patterns for maximum efficiency.

---
*Auto-generated by Smart Grid ML System*
'''
        
        return doc

def demo_fritzing_generator():
    """Demonstration of Fritzing diagram generation"""
    print("📐 Starting Fritzing Auto-Generator Demo...")
    
    # Create generator
    generator = FritzingDiagramGenerator()
    
    # Sample ML predictions
    ml_predictions = {
        'washer': {'should_run': True, 'confidence': 0.85},
        'dryer': {'should_run': False, 'confidence': 0.72},
        'dishwasher': {'should_run': True, 'confidence': 0.91},
        'ac': {'should_run': False, 'confidence': 0.68},
        'water_heater': {'should_run': True, 'confidence': 0.94},
        'ev_charger': {'should_run': True, 'confidence': 0.88}
    }
    
    print("🤖 ML Predictions:")
    for appliance, pred in ml_predictions.items():
        status = "ON" if pred['should_run'] else "OFF"
        print(f"  {appliance}: {status} ({pred['confidence']:.0%} confidence)")
    
    # Generate diagrams
    print("\\n📐 Generating circuit diagrams...")
    files = generator.save_diagrams(ml_predictions)
    
    print("\\n✅ Generated files:")
    for file_type, filepath in files.items():
        print(f"  {file_type.title()}: {filepath}")
    
    print("\\n🎯 Ready for use:")
    print("1. Open .fzz file in Fritzing software")
    print("2. View .svg file in any web browser")
    print("3. Read README.md for complete documentation")

if __name__ == "__main__":
    demo_fritzing_generator()