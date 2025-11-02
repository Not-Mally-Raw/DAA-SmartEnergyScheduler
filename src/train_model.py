"""
ML Model Training Script for Smart Energy Scheduler
Trains XGBoost model with synthetic data and saves it for inference.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import logging
from datetime import datetime

from appliances import ApplianceManager
from ml_model import MLSchedulingModel

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Main training function."""
    
    print("🤖 Smart Energy Scheduler - ML Model Training")
    print("=" * 60)
    
    # Initialize components
    logger.info("Initializing appliance manager and ML model...")
    appliance_manager = ApplianceManager()
    ml_model = MLSchedulingModel(appliance_manager)
    
    # Configuration
    num_training_days = 1000
    model_save_path = "../models/xgboost_scheduler"
    data_save_path = "../data/training_data"
    
    print(f"Training Configuration:")
    print(f"  Training Days: {num_training_days}")
    print(f"  Model Save Path: {model_save_path}")
    print(f"  Data Save Path: {data_save_path}")
    print()
    
    try:
        # Step 1: Generate training data
        print("📊 Step 1: Generating Training Data")
        print("-" * 40)
        
        features_df, labels_series = ml_model.generate_training_data(
            num_days=num_training_days,
            save_path=data_save_path
        )
        
        print(f"✅ Generated {len(features_df)} training samples")
        print(f"   Positive samples: {labels_series.sum()} ({labels_series.mean():.2%})")
        print()
        
        # Step 2: Train model
        print("🧠 Step 2: Training XGBoost Model")
        print("-" * 40)
        
        training_metrics = ml_model.train_model(
            features_df,
            labels_series,
            test_size=0.2,
            save_path=model_save_path
        )
        
        print(f"✅ Model training completed")
        print(f"   Test Accuracy: {training_metrics['accuracy']:.4f}")
        print(f"   Training Samples: {training_metrics['train_size']}")
        print(f"   Test Samples: {training_metrics['test_size']}")
        print()
        
        # Step 3: Test model inference
        print("🔬 Step 3: Testing Model Inference")
        print("-" * 40)
        
        from rule_based import create_sample_pricing_profile, create_sample_renewable_profile
        
        test_pricing = create_sample_pricing_profile()
        test_renewable = create_sample_renewable_profile()
        
        predicted_schedule = ml_model.predict_appliance_schedule(
            test_pricing,
            test_renewable,
            threshold=0.5
        )
        
        print(f"✅ Inference test completed")
        print(f"   Predicted schedule for {len(predicted_schedule)} appliances:")
        
        from appliances import slot_to_time_string
        for app_name, slots in predicted_schedule.items():
            if slots:
                start_time = slot_to_time_string(slots[0])
                end_time = slot_to_time_string(slots[-1])
                print(f"     {app_name}: {start_time} - {end_time} ({len(slots)} slots)")
        
        print()
        
        # Step 4: Feature importance analysis
        print("📈 Step 4: Feature Importance Analysis")
        print("-" * 40)
        
        feature_importance = training_metrics['feature_importance']
        top_features = sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)[:10]
        
        print("Top 10 most important features:")
        for i, (feature, importance) in enumerate(top_features, 1):
            print(f"  {i:2d}. {feature:25s}: {importance:.4f}")
        
        print()
        
        # Success message
        print("🎉 Training Pipeline Completed Successfully!")
        print("=" * 60)
        print(f"Model saved to: {model_save_path}_model.joblib")
        print(f"Metadata saved to: {model_save_path}_metadata.json")
        print(f"Training data saved to: {data_save_path}_features.csv")
        print()
        print("To use the trained model:")
        print("1. Copy model files to your project")
        print("2. Load model using: scheduler.load_ml_model('path/to/model')")
        print("3. Use ML_ONLY or HYBRID_RULE_ML scheduling modes")
        
    except Exception as e:
        logger.error(f"Training failed: {str(e)}")
        print(f"❌ Training failed: {str(e)}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)