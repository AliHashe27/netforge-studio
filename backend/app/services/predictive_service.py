"""
Predictive Network Health & Multi-Level Anomaly Detection Engine
Level 1: Rule-based Thresholds & Trend Detection
Level 2: Statistical Anomaly Detection (Rolling Mean, Standard Deviation, Z-Score)
Level 3: Explainable Risk Scoring (0-100) & Transparent ML Architecture
"""

import math
import json
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import Device, TelemetryMetric, AnomalyEvent, RiskPrediction


def calculate_z_score(val: float, history: List[float]) -> (float, float):
    """Calculates baseline mean and Z-Score: (val - mean) / std_dev."""
    if not history or len(history) < 2:
        return val, 0.0
    mean = sum(history) / len(history)
    variance = sum((x - mean) ** 2 for x in history) / (len(history) - 1)
    std_dev = math.sqrt(variance)
    if std_dev == 0:
        return mean, 0.0
    z = (val - mean) / std_dev
    return mean, z


def analyze_device_telemetry(db: Session, device: Device, current_metric: TelemetryMetric) -> RiskPrediction:
    """
    Executes the 3-level predictive analysis pipeline on a device snapshot:
    1. Collects recent telemetry window (last 20 readings).
    2. Runs statistical anomaly tests for CPU, Memory, Interface Errors, Packet Drops.
    3. Calculates an explainable 0-100 Risk Score with weighted factors.
    4. Generates an Early Warning & Actionable Recommendation.
    """
    # Fetch recent historical metrics for this device
    history = db.query(TelemetryMetric).filter(
        TelemetryMetric.device_id == device.id,
        TelemetryMetric.id != current_metric.id
    ).order_by(TelemetryMetric.timestamp.desc()).limit(20).all()

    cpu_hist = [m.cpu_util for m in history]
    mem_hist = [m.memory_util for m in history]
    err_hist = [float(m.interface_errors) for m in history]
    drop_hist = [float(m.packet_drops) for m in history]

    reasons = []
    factors = {
        "cpu_trend": 0,
        "memory_trend": 0,
        "interface_errors": 0,
        "packet_drops": 0,
        "anomalies_drift": 0
    }

    # -------------------------------------------------------------
    # 1. CPU Analysis (Thresholds + Z-score + Trend)
    # -------------------------------------------------------------
    cpu_mean, cpu_z = calculate_z_score(current_metric.cpu_util, cpu_hist)
    is_cpu_increasing = len(cpu_hist) >= 3 and current_metric.cpu_util > cpu_hist[0] > cpu_hist[1]

    if current_metric.cpu_util >= 80.0:
        factors["cpu_trend"] = 25
        reasons.append(f"CPU utilization is critical ({current_metric.cpu_util:.1f}% >= 80%).")
    elif current_metric.cpu_util >= 60.0 or is_cpu_increasing:
        factors["cpu_trend"] = 18
        reasons.append(f"CPU shows consistent increasing trend (current: {current_metric.cpu_util:.1f}%).")
    elif cpu_z > 2.0:
        factors["cpu_trend"] = 12
        reasons.append(f"CPU deviated significantly from historical baseline (Z-Score: +{cpu_z:.2f}).")

    if cpu_z > 2.5:
        # Record statistical anomaly
        anom = AnomalyEvent(
            device_id=device.id,
            metric_name="cpu_util",
            value=current_metric.cpu_util,
            baseline_mean=cpu_mean,
            z_score=cpu_z,
            severity="CRITICAL" if current_metric.cpu_util >= 80 else "WARNING",
            message=f"CPU spike detected: {current_metric.cpu_util:.1f}% vs baseline {cpu_mean:.1f}% (Z: {cpu_z:.1f})",
            timestamp=datetime.now(timezone.utc)
        )
        db.add(anom)

    # -------------------------------------------------------------
    # 2. Memory Analysis
    # -------------------------------------------------------------
    mem_mean, mem_z = calculate_z_score(current_metric.memory_util, mem_hist)
    if current_metric.memory_util >= 85.0:
        factors["memory_trend"] = 20
        reasons.append(f"Memory allocation is dangerously high ({current_metric.memory_util:.1f}%).")
    elif mem_z > 2.0:
        factors["memory_trend"] = 12
        reasons.append(f"Abnormal memory consumption trend (Z-Score: +{mem_z:.2f}).")

    # -------------------------------------------------------------
    # 3. Interface Errors & CRC Analysis
    # -------------------------------------------------------------
    err_mean, err_z = calculate_z_score(float(current_metric.interface_errors), err_hist)
    is_err_increasing = len(err_hist) >= 2 and current_metric.interface_errors > err_hist[0]

    if current_metric.interface_errors >= 50 or (current_metric.interface_errors > 10 and is_err_increasing):
        factors["interface_errors"] = 25
        reasons.append(f"Interface error counter increasing rapidly ({current_metric.interface_errors} errors recorded).")
    elif current_metric.interface_errors > 5:
        factors["interface_errors"] = 15
        reasons.append(f"Elevated interface error rate detected ({current_metric.interface_errors} errors).")

    if err_z > 2.0 and current_metric.interface_errors > 5:
        anom = AnomalyEvent(
            device_id=device.id,
            metric_name="interface_errors",
            value=float(current_metric.interface_errors),
            baseline_mean=err_mean,
            z_score=err_z,
            severity="WARNING",
            message=f"Interface CRC/Input errors anomaly: {current_metric.interface_errors} (Z: {err_z:.1f})",
            timestamp=datetime.now(timezone.utc)
        )
        db.add(anom)

    # -------------------------------------------------------------
    # 4. Packet Drops Analysis
    # -------------------------------------------------------------
    if current_metric.packet_drops >= 20:
        factors["packet_drops"] = 15
        reasons.append(f"Buffer congestion: high packet drops ({current_metric.packet_drops} drops).")
    elif current_metric.packet_drops > 0:
        factors["packet_drops"] = 8
        reasons.append(f"Intermittent packet drops detected ({current_metric.packet_drops} drops).")

    # -------------------------------------------------------------
    # 5. Drift & Historical Anomaly Count
    # -------------------------------------------------------------
    recent_anomalies_count = db.query(AnomalyEvent).filter(
        AnomalyEvent.device_id == device.id,
        AnomalyEvent.timestamp >= datetime.now(timezone.utc) - timedelta(hours=1)
    ).count()

    if recent_anomalies_count >= 2:
        factors["anomalies_drift"] = 10
        reasons.append(f"Device experienced {recent_anomalies_count} recent operational anomalies.")

    # -------------------------------------------------------------
    # 6. Calculate Explainable Normalized Risk Score (0 - 100)
    # -------------------------------------------------------------
    total_score = min(100, sum(factors.values()))

    if total_score >= 81:
        risk_level = "CRITICAL"
        rec = f"URGENT: Imminent failure risk on {device.name}. Investigate interface errors and CPU runaway processes immediately."
    elif total_score >= 61:
        risk_level = "HIGH"
        rec = f"EARLY WARNING: Device {device.name} exhibits abnormal degradation. Inspect interface cabling and high-utilization processes."
    elif total_score >= 31:
        risk_level = "MEDIUM"
        rec = f"ADVISORY: Moderate telemetry deviation observed on {device.name}. Monitor ongoing metrics for further increases."
    else:
        risk_level = "LOW"
        rec = f"Normal operations. Device {device.name} telemetry conforms to baseline parameters."

    if not reasons:
        reasons.append("All network telemetry indicators are within normal healthy thresholds.")

    prediction = RiskPrediction(
        device_id=device.id,
        risk_score=total_score,
        risk_level=risk_level,
        confidence="STATISTICAL_RULE_CONFIRMED",
        factors=json.dumps({"breakdown": factors, "reasons": reasons}),
        recommendation=rec,
        timestamp=datetime.now(timezone.utc)
    )
    db.add(prediction)
    db.commit()
    db.refresh(prediction)
    return prediction
