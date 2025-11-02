# SmartEnergyScheduler: IoT Energy Optimization System

A real-time smart home energy scheduler that minimizes electricity cost and grid stress using ML, optimization algorithms, IoT simulation, and **Raspberry Pi GPIO PWM control**.

## ✨ New Features

- **🔌 Real GPIO PWM Control**: Direct Raspberry Pi hardware integration
- **🏠 Enhanced Home Appliance Visuals**: Beautiful gradient cards with room locations
- **📊 Live Power Consumption Graphs**: Real-time metrics with simulation cycle
- **🎮 Live Simulation Control**: Start/pause/reset with variable speed control
- **🌐 Remote Pi Integration**: SSH-based monitoring and control
- **⚡ Advanced Analytics**: Cost tracking, PAR visualization, efficiency metrics

## Core Features

- **Real-time IoT Control**: Visual LED simulation via Wokwi + Real GPIO PWM
- **Cost Optimization**: 25-45% savings under dynamic pricing
- **Grid Stability**: 40-45% Peak-to-Average Ratio reduction
- **ML-Powered**: XGBoost for fast appliance scheduling prediction
- **Multiple Algorithms**: Rule-based + Knapsack + Machine Learning
- **Live Monitoring**: Real-time power consumption with auto-refresh

## System Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Pricing &     │    │   Smart Energy   │    │  Raspberry Pi   │
│   RES Data      │───▶│    Scheduler     │───▶│   GPIO PWM      │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                               │                         │
                               ▼                         ▼
                       ┌──────────────────┐    ┌─────────────────┐
                       │   Streamlit      │    │     Wokwi       │
                       │   Dashboard      │    │   Simulation    │
                       └──────────────────┘    └─────────────────┘
```

## 🚀 Quick Start

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Train ML Model**:
   ```bash
   python src/train_model.py
   ```

3. **Optional: Setup Wokwi Simulation**:
   - Open `wokwi/smart_home_controller.wokwi` in [Wokwi](https://wokwi.com)
   - Click "Start Simulation"

4. **Run Enhanced Dashboard**:
   ```bash
   streamlit run src/dashboard.py
   ```
   
   **Or run demo script**:
   streamlit run src/dashboard.py
   ```

## Project Structure

```
SmartEnergyScheduler/
├── src/
│   ├── appliances.py          # Appliance models and definitions
│   ├── scheduler.py           # Main scheduling engine
│   ├── rule_based.py          # Rule-based scheduler
│   ├── knapsack_solver.py     # MKP optimization
│   ├── ml_model.py            # XGBoost training and inference
│   ├── main.py                # Main controller (Python host)
│   ├── dashboard.py           # Streamlit dashboard
│   └── train_model.py         # ML model training script
├── wokwi/
│   ├── smart_home_controller.ino  # Arduino code for Wokwi
│   └── diagram.json               # Wokwi circuit definition
├── models/
│   └── xgboost_model.json     # Trained ML model
├── data/
│   └── sample_data.json       # Sample pricing and RES data
└── requirements.txt
```

## Appliances Simulated

| Appliance | Power (W) | Type | Priority | LED Pin |
|-----------|-----------|------|----------|---------|
| Fridge | 150 | Non-shiftable | 10 | Pin 2 |
| TV | 200 | Non-shiftable | 8 | Pin 3 |
| Washing Machine | 2000 | Shiftable | 7 | Pin 4 |
| Fan | 75 | Shiftable | 6 | Pin 5 |
| Mobile Charger | 20 | Shiftable | 5 | Pin 6 |
| Light | 60 | Shiftable | 4 | Pin 7 |

## Algorithms Used

1. **Rule-Based Scheduling**: Fast scheduling for non-shiftable and high-priority appliances
2. **Multiple Knapsack Problem (MKP)**: Optimal load distribution across time slots
3. **XGBoost ML Model**: Real-time prediction for fast scheduling decisions

## Performance Targets

- **Cost Reduction**: 25-45% under Time-of-Use pricing
- **PAR Reduction**: 40-45% for improved grid stability
- **Response Time**: < 200ms for complete scheduling cycle
- **ML Inference**: < 5ms per appliance prediction

## License

MIT License - see LICENSE file for details.