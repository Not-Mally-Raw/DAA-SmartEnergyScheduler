"""
Machine Learning Model for Smart Energy Scheduling
XGBoost model for fast appliance scheduling prediction and inference.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Optional
import logging
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import xgboost as xgb
import joblib
import json
from datetime import datetime, timedelta
import random

from appliances import Appliance, ApplianceManager, slot_to_time_string
from rule_based import RuleBasedScheduler, create_sample_pricing_profile, create_sample_renewable_profile
from knapsack_solver import MultipleKnapsackSolver

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MLSchedulingModel:
    """
    XGBoost model for predicting optimal appliance scheduling decisions.
    Trained on synthetic data generated from rule-based and MKP solutions.
    """
    
    def __init__(self, appliance_manager: ApplianceManager):
        self.appliance_manager = appliance_manager
        self.model = None
        self.feature_names = None
        self.label_encoders = {}
        
        # Model parameters
        self.xgb_params = {
            'objective': 'binary:logistic',
            'max_depth': 6,
            'learning_rate': 0.1,
            'n_estimators': 200,
            'subsample': 0.8,
            'colsample_bytree': 0.8,
            'random_state': 42,
            'eval_metric': 'logloss',
            'use_label_encoder': False
        }
    
    def generate_training_data(self, 
                              num_days: int = 1000,
                              save_path: Optional[str] = None) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Generate synthetic training data using rule-based and MKP schedulers.
        
        Args:
            num_days: Number of days to simulate
            save_path: Optional path to save the dataset
            
        Returns:
            (features_df, labels_series)
        """
        logger.info(f"Generating training data for {num_days} days...")
        
        # Initialize schedulers
        rule_scheduler = RuleBasedScheduler(self.appliance_manager)
        mkp_solver = MultipleKnapsackSolver(self.appliance_manager)
        
        features_list = []
        labels_list = []
        
        for day in range(num_days):
            if day % 100 == 0:
                logger.info(f"Processing day {day}/{num_days}")
            
            # Generate varied pricing and renewable profiles
            pricing_profile = self._generate_varied_pricing()
            renewable_profile = self._generate_varied_renewable()
            
            # Get ground truth schedule using hybrid approach
            remaining_apps = self.appliance_manager.get_shiftable_appliances()
            
            # Use rule-based for some days, MKP for others to get variety
            if day % 3 == 0:
                schedule = rule_scheduler.schedule_appliances(
                    pricing_profile, renewable_profile
                ).appliance_schedules
            else:
                schedule = mkp_solver.solve_hybrid_mkp(
                    remaining_apps, pricing_profile, renewable_profile
                )
            
            # Generate features and labels for this day
            day_features, day_labels = self._extract_features_labels(
                pricing_profile, renewable_profile, schedule, day
            )
            
            features_list.extend(day_features)
            labels_list.extend(day_labels)
        
        # Convert to DataFrames
        features_df = pd.DataFrame(features_list)
        labels_series = pd.Series(labels_list)
        
        # Store feature names
        self.feature_names = features_df.columns.tolist()
        
        logger.info(f"Generated {len(features_df)} training samples")
        logger.info(f"Positive samples: {labels_series.sum()} ({labels_series.mean():.2%})")
        
        # Save if requested
        if save_path:
            features_df.to_csv(f"{save_path}_features.csv", index=False)
            labels_series.to_csv(f"{save_path}_labels.csv", index=False)
            logger.info(f"Saved training data to {save_path}")
        
        return features_df, labels_series
    
    def _generate_varied_pricing(self) -> List[float]:
        """Generate varied pricing profiles for training diversity."""
        
        # Base TOU profile
        base_pricing = create_sample_pricing_profile()
        
        # Add variations
        pricing_type = random.choice(['tou', 'cpp', 'rtp'])
        
        if pricing_type == 'tou':  # Time-of-Use
            multiplier = random.uniform(0.8, 1.5)
            return [price * multiplier for price in base_pricing]
        
        elif pricing_type == 'cpp':  # Critical Peak Pricing
            # Random critical peak event
            peak_start = random.randint(60, 80)  # 3-8 PM
            peak_duration = random.randint(8, 16)  # 2-4 hours
            
            pricing = base_pricing.copy()
            for i in range(peak_start, min(peak_start + peak_duration, 96)):
                pricing[i] *= random.uniform(3, 6)  # High critical peak price
            
            return pricing
        
        else:  # Real-Time Pricing
            # Add random variation to each slot
            pricing = []
            for base_price in base_pricing:
                variation = random.uniform(0.7, 1.8)
                pricing.append(base_price * variation)
            
            return pricing
    
    def _generate_varied_renewable(self) -> List[float]:
        """Generate varied renewable generation profiles."""
        
        base_renewable = create_sample_renewable_profile()
        
        # Weather variations
        weather = random.choice(['sunny', 'cloudy', 'partly_cloudy'])
        
        if weather == 'sunny':
            multiplier = random.uniform(0.9, 1.2)
            return [gen * multiplier for gen in base_renewable]
        
        elif weather == 'cloudy':
            multiplier = random.uniform(0.2, 0.6)
            return [gen * multiplier for gen in base_renewable]
        
        else:  # Partly cloudy
            renewable = []
            for gen in base_renewable:
                # Random fluctuations
                variation = random.uniform(0.4, 1.1)
                renewable.append(gen * variation)
            
            return renewable
    
    def _extract_features_labels(self,
                                pricing_profile: List[float],
                                renewable_profile: List[float],
                                schedule: Dict[str, List[int]],
                                day_id: int) -> Tuple[List[Dict], List[int]]:
        """Extract features and labels from a single day's schedule."""
        
        features = []
        labels = []
        
        # Create load profile from schedule
        load_per_slot = [0.0] * 96
        for app_name, slots in schedule.items():
            appliance = self.appliance_manager.get_appliance_by_name(app_name)
            if appliance:
                for slot in slots:
                    if 0 <= slot < 96:
                        load_per_slot[slot] += appliance.power_consumption
        
        # Generate samples for each appliance and time slot
        for appliance in self.appliance_manager.get_shiftable_appliances():
            feasible_slots = appliance.get_feasible_slots()
            
            for slot in range(96):
                # Skip if slot is not feasible for this appliance
                if slot not in feasible_slots:
                    continue
                
                # Extract features for this (appliance, slot) pair
                feature_dict = {
                    # Time features
                    'slot': slot,
                    'hour': slot // 4,
                    'minute': (slot % 4) * 15,
                    'is_morning': 1 if 6 <= slot // 4 < 12 else 0,
                    'is_afternoon': 1 if 12 <= slot // 4 < 18 else 0,
                    'is_evening': 1 if 18 <= slot // 4 < 22 else 0,
                    'is_night': 1 if slot // 4 >= 22 or slot // 4 < 6 else 0,
                    'is_weekend': 1 if day_id % 7 in [5, 6] else 0,
                    
                    # Pricing features
                    'price_current': pricing_profile[slot],
                    'price_avg_day': np.mean(pricing_profile),
                    'price_min_day': np.min(pricing_profile),
                    'price_max_day': np.max(pricing_profile),
                    'price_relative': pricing_profile[slot] / np.mean(pricing_profile),
                    
                    # Renewable features
                    'renewable_current': renewable_profile[slot],
                    'renewable_avg_day': np.mean(renewable_profile),
                    'renewable_max_day': np.max(renewable_profile),
                    'renewable_ratio': renewable_profile[slot] / max(np.max(renewable_profile), 0.1),
                    
                    # Load features
                    'load_current': load_per_slot[slot],
                    'load_capacity_ratio': load_per_slot[slot] / 3000,  # Max load ratio
                    'available_capacity': max(0, 3000 - load_per_slot[slot]),
                    
                    # Appliance features
                    'app_power': appliance.power_consumption,
                    'app_duration': appliance.duration,
                    'app_priority': appliance.priority,
                    'app_energy_total': appliance.get_energy_consumption(),
                    'app_fits_capacity': 1 if load_per_slot[slot] + appliance.power_consumption <= 3000 else 0,
                    
                    # Preference features
                    'in_preferred_slots': 1 if (appliance.user_preferred_slots and 
                                               slot in appliance.user_preferred_slots) else 0,
                    'distance_to_preferred': self._distance_to_preferred_slot(appliance, slot),
                    
                    # Context features (rolling windows)
                    'price_trend_3h': self._calculate_trend(pricing_profile, slot, 12),  # 3 hours
                    'renewable_trend_3h': self._calculate_trend(renewable_profile, slot, 12),
                    'load_trend_3h': self._calculate_trend(load_per_slot, slot, 12),
                }
                
                # Label: 1 if appliance runs in this slot, 0 otherwise
                label = 1 if (appliance.name in schedule and 
                             slot in schedule[appliance.name]) else 0
                
                features.append(feature_dict)
                labels.append(label)
        
        return features, labels
    
    def _distance_to_preferred_slot(self, appliance: Appliance, slot: int) -> float:
        """Calculate distance to nearest preferred slot."""
        if not appliance.user_preferred_slots:
            return 0.0
        
        distances = [abs(slot - pref_slot) for pref_slot in appliance.user_preferred_slots]
        return min(distances)
    
    def _calculate_trend(self, values: List[float], center_slot: int, window: int) -> float:
        """Calculate trend (slope) in a window around the center slot."""
        start = max(0, center_slot - window // 2)
        end = min(len(values), center_slot + window // 2)
        
        if end - start < 3:
            return 0.0
        
        window_values = values[start:end]
        x = np.arange(len(window_values))
        
        # Simple linear regression slope
        n = len(x)
        slope = (n * np.sum(x * window_values) - np.sum(x) * np.sum(window_values)) / \
                (n * np.sum(x**2) - np.sum(x)**2 + 1e-10)
        
        return slope
    
    def train_model(self, 
                   features_df: pd.DataFrame, 
                   labels_series: pd.Series,
                   test_size: float = 0.2,
                   save_path: Optional[str] = None) -> Dict[str, float]:
        """
        Train the XGBoost model on the provided data.
        
        Args:
            features_df: Feature matrix
            labels_series: Target labels
            test_size: Fraction of data for testing
            save_path: Optional path to save the trained model
            
        Returns:
            Dictionary with training metrics
        """
        logger.info("Training XGBoost model...")
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            features_df, labels_series, test_size=test_size, 
            random_state=42, stratify=labels_series
        )
        
        logger.info(f"Training set: {len(X_train)} samples")
        logger.info(f"Test set: {len(X_test)} samples")
        
        # Train model
        self.model = xgb.XGBClassifier(**self.xgb_params)
        
        # Fit with early stopping
        eval_set = [(X_train, y_train), (X_test, y_test)]
        self.model.fit(
            X_train, y_train,
            eval_set=eval_set,
            early_stopping_rounds=20,
            verbose=False
        )
        
        # Evaluate
        y_pred = self.model.predict(X_test)
        y_pred_proba = self.model.predict_proba(X_test)[:, 1]
        
        accuracy = accuracy_score(y_test, y_pred)
        
        logger.info(f"Training completed. Test accuracy: {accuracy:.4f}")
        
        # Feature importance
        feature_importance = dict(zip(
            features_df.columns, 
            self.model.feature_importances_
        ))
        
        top_features = sorted(feature_importance.items(), 
                            key=lambda x: x[1], reverse=True)[:10]
        
        logger.info("Top 10 important features:")
        for feature, importance in top_features:
            logger.info(f"  {feature}: {importance:.4f}")
        
        # Save model if requested
        if save_path:
            self.save_model(save_path)
        
        return {
            'accuracy': accuracy,
            'train_size': len(X_train),
            'test_size': len(X_test),
            'feature_importance': feature_importance
        }
    
    def predict_appliance_schedule(self,
                                  pricing_profile: List[float],
                                  renewable_profile: List[float] = None,
                                  existing_load: List[float] = None,
                                  threshold: float = 0.5) -> Dict[str, List[int]]:
        """
        Predict appliance schedule using the trained ML model.
        
        Args:
            pricing_profile: List of 96 electricity prices
            renewable_profile: List of 96 renewable generation values
            existing_load: List of 96 existing load values
            threshold: Decision threshold for binary classification
            
        Returns:
            Dictionary mapping appliance names to scheduled time slots
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train_model() first.")
        
        if renewable_profile is None:
            renewable_profile = [0.0] * 96
        if existing_load is None:
            existing_load = [0.0] * 96
        
        schedule = {}
        current_load = existing_load.copy()
        
        # Process appliances by priority (highest first)
        shiftable_apps = sorted(
            self.appliance_manager.get_shiftable_appliances(),
            key=lambda x: x.priority, reverse=True
        )
        
        for appliance in shiftable_apps:
            # Get predictions for all feasible slots
            feasible_slots = appliance.get_feasible_slots()
            slot_predictions = []
            
            for slot in feasible_slots:
                # Check capacity constraint
                if current_load[slot] + appliance.power_consumption > 3000:
                    continue
                
                # Create feature vector
                features = self._create_prediction_features(
                    appliance, slot, pricing_profile, renewable_profile, current_load
                )
                
                # Predict probability
                feature_df = pd.DataFrame([features])
                prob = self.model.predict_proba(feature_df)[0, 1]
                
                slot_predictions.append((slot, prob))
            
            # Find best continuous window
            best_schedule = self._find_best_continuous_window(
                appliance, slot_predictions, threshold
            )
            
            if best_schedule:
                schedule[appliance.name] = best_schedule
                
                # Update load
                for slot in best_schedule:
                    current_load[slot] += appliance.power_consumption
        
        return schedule
    
    def _create_prediction_features(self,
                                  appliance: Appliance,
                                  slot: int,
                                  pricing_profile: List[float],
                                  renewable_profile: List[float],
                                  load_per_slot: List[float]) -> Dict:
        """Create feature vector for prediction."""
        
        return {
            # Time features
            'slot': slot,
            'hour': slot // 4,
            'minute': (slot % 4) * 15,
            'is_morning': 1 if 6 <= slot // 4 < 12 else 0,
            'is_afternoon': 1 if 12 <= slot // 4 < 18 else 0,
            'is_evening': 1 if 18 <= slot // 4 < 22 else 0,
            'is_night': 1 if slot // 4 >= 22 or slot // 4 < 6 else 0,
            'is_weekend': 0,  # Assume weekday for prediction
            
            # Pricing features
            'price_current': pricing_profile[slot],
            'price_avg_day': np.mean(pricing_profile),
            'price_min_day': np.min(pricing_profile),
            'price_max_day': np.max(pricing_profile),
            'price_relative': pricing_profile[slot] / np.mean(pricing_profile),
            
            # Renewable features
            'renewable_current': renewable_profile[slot],
            'renewable_avg_day': np.mean(renewable_profile),
            'renewable_max_day': np.max(renewable_profile),
            'renewable_ratio': renewable_profile[slot] / max(np.max(renewable_profile), 0.1),
            
            # Load features
            'load_current': load_per_slot[slot],
            'load_capacity_ratio': load_per_slot[slot] / 3000,
            'available_capacity': max(0, 3000 - load_per_slot[slot]),
            
            # Appliance features
            'app_power': appliance.power_consumption,
            'app_duration': appliance.duration,
            'app_priority': appliance.priority,
            'app_energy_total': appliance.get_energy_consumption(),
            'app_fits_capacity': 1 if load_per_slot[slot] + appliance.power_consumption <= 3000 else 0,
            
            # Preference features
            'in_preferred_slots': 1 if (appliance.user_preferred_slots and 
                                       slot in appliance.user_preferred_slots) else 0,
            'distance_to_preferred': self._distance_to_preferred_slot(appliance, slot),
            
            # Context features
            'price_trend_3h': self._calculate_trend(pricing_profile, slot, 12),
            'renewable_trend_3h': self._calculate_trend(renewable_profile, slot, 12),
            'load_trend_3h': self._calculate_trend(load_per_slot, slot, 12),
        }
    
    def _find_best_continuous_window(self,
                                   appliance: Appliance,
                                   slot_predictions: List[Tuple[int, float]],
                                   threshold: float) -> Optional[List[int]]:
        """Find best continuous window of required duration."""
        
        if not slot_predictions:
            return None
        
        # Sort by probability (highest first)
        slot_predictions.sort(key=lambda x: x[1], reverse=True)
        
        # Try to find continuous windows starting from high-probability slots
        for start_slot, start_prob in slot_predictions:
            if start_prob < threshold:
                break
            
            # Check if we can create a continuous window
            window = []
            for i in range(appliance.duration):
                slot = start_slot + i
                if slot >= 96:
                    break
                
                # Find prediction for this slot
                slot_prob = None
                for s, p in slot_predictions:
                    if s == slot:
                        slot_prob = p
                        break
                
                if slot_prob is None or slot_prob < threshold * 0.7:  # Relaxed threshold
                    break
                
                window.append(slot)
            
            if len(window) == appliance.duration:
                return window
        
        return None
    
    def save_model(self, path: str):
        """Save the trained model and metadata."""
        if self.model is None:
            raise ValueError("No model to save")
        
        # Save model
        model_path = f"{path}_model.joblib"
        joblib.dump(self.model, model_path)
        
        # Save metadata
        metadata = {
            'feature_names': self.feature_names,
            'xgb_params': self.xgb_params,
            'model_type': 'XGBClassifier',
            'created_at': datetime.now().isoformat()
        }
        
        metadata_path = f"{path}_metadata.json"
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        logger.info(f"Model saved to {model_path}")
        logger.info(f"Metadata saved to {metadata_path}")
    
    def load_model(self, path: str):
        """Load a trained model and metadata."""
        # Load model
        model_path = f"{path}_model.joblib"
        self.model = joblib.load(model_path)
        
        # Load metadata
        metadata_path = f"{path}_metadata.json"
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)
        
        self.feature_names = metadata['feature_names']
        self.xgb_params = metadata['xgb_params']
        
        logger.info(f"Model loaded from {model_path}")

# Sample usage and testing
if __name__ == "__main__":
    # Create test environment
    manager = ApplianceManager()
    ml_model = MLSchedulingModel(manager)
    
    print("ML Model Training Pipeline Test")
    print("=" * 50)
    
    # Generate training data
    print("Generating training data...")
    features_df, labels_series = ml_model.generate_training_data(
        num_days=100,  # Small dataset for testing
        save_path="../data/sample_training_data"
    )
    
    # Train model
    print("Training model...")
    metrics = ml_model.train_model(
        features_df, labels_series,
        save_path="../models/sample_model"
    )
    
    print(f"Training metrics: {metrics}")
    
    # Test prediction
    print("\nTesting prediction...")
    pricing = create_sample_pricing_profile()
    renewable = create_sample_renewable_profile()
    
    predicted_schedule = ml_model.predict_appliance_schedule(pricing, renewable)
    
    print(f"Predicted schedule for {len(predicted_schedule)} appliances:")
    for app_name, slots in predicted_schedule.items():
        if slots:
            start_time = slot_to_time_string(slots[0])
            end_time = slot_to_time_string(slots[-1])
            print(f"  {app_name}: {start_time} - {end_time} ({len(slots)} slots)")