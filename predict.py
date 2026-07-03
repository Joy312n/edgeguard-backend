import sys
import json
import joblib
import pandas as pd
import warnings

warnings.filterwarnings('ignore')

def main():
    try:
        input_data = json.loads(sys.argv[1])
        
        # Load models
        model = joblib.load('edgeguard_rf_model.joblib')
        metadata = joblib.load('model_metadata.joblib')
        features = metadata['features']
        global_importances = metadata['global_importances']
        
        input_values = [input_data[f] for f in features]
        input_df = pd.DataFrame([input_values], columns=features)
        
        prediction = int(model.predict(input_df)[0])
        failure_prob = float(model.predict_proba(input_df)[0][1])
        health_score = int((1 - failure_prob) * 100)
        
        if health_score > 80: status = "Healthy"
        elif health_score > 40: status = "Maintenance Required"
        else: status = "High Failure Risk"
            
        # ==========================================
        # UPGRADED XAI LOGIC (Operating Bands & Severity)
        # ==========================================
        explanations = []
        
        # Define normal operating bands (min, max)
        operating_bands = {
            'air_temperature': (295.0, 305.0),
            'process_temperature': (305.0, 315.0),
            'rotational_speed': (1350.0, 1650.0),
            'torque': (30.0, 50.0),
            'tool_wear': (0.0, 150.0)
        }
        
        for f in features:
            val = input_data[f]
            min_val, max_val = operating_bands[f]
            weight = global_importances[f]
            
            severity = None
            reason = ""
            
            # Check for HIGH anomalies
            if val > max_val:
                overage = ((val - max_val) / max_val) * 100
                severity = "critical" if overage > 15 else "warning"
                reason = f"Exceeds max threshold by {overage:.1f}% ({val} vs limit {max_val})"
            
            # Check for LOW anomalies (ignore tool wear minimum)
            elif val < min_val and f != 'tool_wear':
                underage = ((min_val - val) / min_val) * 100
                severity = "critical" if underage > 15 else "warning"
                reason = f"Below minimum threshold by {underage:.1f}% ({val} vs limit {min_val})"
                
            if severity:
                explanations.append({
                    "feature": f, 
                    "weight": weight, 
                    "severity": severity,
                    "reason": reason,
                    "val": val
                })
                
        # Sort by mathematical impact on the model
        explanations.sort(key=lambda x: x['weight'], reverse=True)
        top_factors = explanations[:3] if status != "Healthy" else []

        # ==========================================
        # UPGRADED PRESCRIPTIVE ACTIONS (Compound Logic)
        # ==========================================
        recommendations = []
        if status != "Healthy":
            features_flagged = [e['feature'] for e in top_factors]
            
            # Compound Rules
            if 'torque' in features_flagged and 'rotational_speed' in features_flagged:
                recommendations.append("🚨 STALL RISK: Immediate spindle load reduction required. Check drive belts.")
            if 'air_temperature' in features_flagged or 'process_temperature' in features_flagged:
                recommendations.append("🌡️ THERMAL EVENT: Inspect cooling lines and radiator flow rate.")
            if 'tool_wear' in features_flagged:
                wear_val = next((e['val'] for e in top_factors if e['feature'] == 'tool_wear'), 0)
                if wear_val > 200:
                    recommendations.append("⚙️ CRITICAL WEAR: Tool failure imminent. Trigger emergency stop and replace.")
                else:
                    recommendations.append("⚙️ ABRASION WARNING: Schedule tool replacement at next shift change.")
            
            recommendations.append("📋 Log diagnostic code in ERP and notify floor supervisor.")
        else:
            recommendations.append("✓ System operating nominally. No action required.")

        result = {
            "success": True,
            "status": status,
            "health_score": health_score,
            "failure_probability": round(failure_prob, 3),
            "top_factors": top_factors,
            "recommendations": recommendations
        }
        print(json.dumps(result))
        
    except Exception as e:
        print(json.dumps({"success": False, "error": str(e)}))

if __name__ == "__main__":
    main()