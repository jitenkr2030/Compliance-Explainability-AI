"""
Real-time processing pipeline for model monitoring and drift detection.
Uses Redis Streams for event-driven architecture.
"""
import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import redis.asyncio as redis
import logging
from dataclasses import dataclass, asdict

logger = logging.getLogger("shared.realtime")

@dataclass
class ModelEvent:
    """Model monitoring event."""
    event_type: str  # prediction, explanation, bias_scan, drift_detection
    model_id: str
    tenant_id: str
    timestamp: str
    data: Dict[str, Any]
    correlation_id: Optional[str] = None

class RealtimePipeline:
    """Real-time processing pipeline using Redis Streams."""
    
    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self.redis = None
        self.streams = {
            "model_events": "model_events_stream",
            "drift_alerts": "drift_alerts_stream",
            "bias_alerts": "bias_alerts_stream",
            "compliance_alerts": "compliance_alerts_stream"
        }
        
    async def connect(self):
        """Connect to Redis."""
        self.redis = redis.from_url(self.redis_url, decode_responses=True)
        await self.redis.ping()
        logger.info("Connected to Redis stream pipeline")
        
    async def publish_model_event(self, event: ModelEvent):
        """Publish model event to stream."""
        try:
            event_data = asdict(event)
            message_id = await self.redis.xadd(
                self.streams["model_events"],
                event_data,
                maxlen=10000,  # Keep last 10k events
                approximate=True
            )
            logger.debug(f"Published event {event.event_type}: {message_id}")
            return message_id
        except Exception as e:
            logger.error(f"Failed to publish event: {e}")
            raise
            
    async def get_model_events(self, count: int = 100) -> List[Dict]:
        """Retrieve recent model events."""
        try:
            events = await self.redis.xrevrange(
                self.streams["model_events"],
                count=count
            )
            return [{"id": msg_id, **event_data} for msg_id, event_data in events]
        except Exception as e:
            logger.error(f"Failed to retrieve events: {e}")
            return []
            
    async def publish_alert(self, alert_type: str, data: Dict[str, Any]):
        """Publish alert to appropriate stream."""
        stream_name = self.streams.get(alert_type, "compliance_alerts")
        
        alert_data = {
            "alert_type": alert_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data
        }
        
        await self.redis.xadd(
            stream_name,
            alert_data,
            maxlen=1000,
            approximate=True
        )
        logger.info(f"Published {alert_type} alert: {alert_data}")
        
    async def setup_event_consumers(self):
        """Setup event consumers for real-time processing."""
        consumers = [
            ("drift_consumer", self._drift_consumer),
            ("bias_consumer", self._bias_consumer),
            ("compliance_consumer", self._compliance_consumer)
        ]
        
        for consumer_name, consumer_func in consumers:
            asyncio.create_task(self._event_consumer(consumer_name, consumer_func))
            
    async def _event_consumer(self, consumer_name: str, consumer_func):
        """Generic event consumer."""
        stream_name = "model_events_stream"
        group_name = f"{consumer_name}_group"
        consumer_id = f"{consumer_name}_{int(time.time())}"
        
        try:
            # Create consumer group if not exists
            await self.redis.xgroup_create(stream_name, group_name, id="0", mkstream=True)
            
            while True:
                try:
                    # Read new messages
                    messages = await self.redis.xreadgroup(
                        group_name,
                        consumer_id,
                        {stream_name: ">"},
                        count=1,
                        block=5000
                    )
                    
                    if messages:
                        for stream, msgs in messages:
                            for msg_id, msg_data in msgs:
                                await consumer_func(msg_id, msg_data)
                                
                                # Acknowledge message
                                await self.redis.xack(stream_name, group_name, msg_id)
                                
                except Exception as e:
                    logger.error(f"Error in {consumer_name}: {e}")
                    await asyncio.sleep(1)
                    
        except Exception as e:
            logger.error(f"Failed to start {consumer_name}: {e}")
            
    async def _drift_consumer(self, msg_id: str, msg_data: Dict):
        """Consumer for drift detection events."""
        if msg_data.get("event_type") == "prediction":
            # Real-time drift detection
            prediction_data = msg_data.get("data", {})
            model_id = msg_data.get("model_id")
            tenant_id = msg_data.get("tenant_id")
            
            # Check for immediate drift indicators
            confidence = prediction_data.get("confidence", 1.0)
            prediction_value = prediction_data.get("prediction", 0.5)
            
            if confidence < 0.3 or abs(prediction_value - 0.5) > 0.4:
                await self.publish_alert("drift_alerts", {
                    "model_id": model_id,
                    "tenant_id": tenant_id,
                    "message": "Low confidence prediction detected",
                    "confidence": confidence,
                    "prediction": prediction_value,
                    "severity": "medium"
                })
                
    async def _bias_consumer(self, msg_id: str, msg_data: Dict):
        """Consumer for bias monitoring events."""
        if msg_data.get("event_type") == "prediction":
            # Real-time bias detection
            prediction_data = msg_data.get("data", {})
            protected_attrs = prediction_data.get("protected_attributes", {})
            
            # Check for potential bias patterns
            for attr_name, attr_value in protected_attrs.items():
                if attr_value in [0, 1]:  # Binary protected attribute
                    # Log prediction for batch bias analysis
                    bias_event = {
                        "model_id": msg_data.get("model_id"),
                        "tenant_id": msg_data.get("tenant_id"),
                        "protected_attribute": attr_name,
                        "attribute_value": attr_value,
                        "prediction": prediction_data.get("prediction"),
                        "confidence": prediction_data.get("confidence", 1.0),
                        "timestamp": msg_data.get("timestamp")
                    }
                    
                    # Store for batch processing
                    await self.redis.lpush(
                        f"bias_events_{attr_name}",
                        json.dumps(bias_event)
                    )
                    # Keep only last 1000 events
                    await self.redis.ltrim(f"bias_events_{attr_name}", 0, 999)
                    
    async def _compliance_consumer(self, msg_id: str, msg_data: Dict):
        """Consumer for compliance monitoring events."""
        event_type = msg_data.get("event_type")
        
        if event_type == "explanation":
            # Check explanation generation compliance
            explanation_data = msg_data.get("data", {})
            latency = explanation_data.get("latency_ms", 0)
            
            if latency > 5000:  # 5 second SLA
                await self.publish_alert("compliance_alerts", {
                    "alert_type": "sla_violation",
                    "message": f"Explanation generation exceeded SLA: {latency}ms",
                    "model_id": msg_data.get("model_id"),
                    "tenant_id": msg_data.get("tenant_id"),
                    "severity": "high"
                })
                
    async def cleanup(self):
        """Cleanup resources."""
        if self.redis:
            await self.redis.close()

# Global pipeline instance
pipeline = RealtimePipeline()

async def init_pipeline():
    """Initialize the real-time pipeline."""
    await pipeline.connect()
    await pipeline.setup_event_consumers()
    return pipeline

# Event publishing functions
async def publish_prediction_event(model_id: str, tenant_id: str, prediction_data: Dict, correlation_id: str = None):
    """Publish prediction event."""
    event = ModelEvent(
        event_type="prediction",
        model_id=model_id,
        tenant_id=tenant_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        data=prediction_data,
        correlation_id=correlation_id
    )
    await pipeline.publish_model_event(event)

async def publish_explanation_event(model_id: str, tenant_id: str, explanation_data: Dict, correlation_id: str = None):
    """Publish explanation event."""
    event = ModelEvent(
        event_type="explanation",
        model_id=model_id,
        tenant_id=tenant_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        data=explanation_data,
        correlation_id=correlation_id
    )
    await pipeline.publish_model_event(event)

async def publish_drift_alert(model_id: str, tenant_id: str, drift_metrics: Dict):
    """Publish drift alert."""
    await pipeline.publish_alert("drift_alerts", {
        "model_id": model_id,
        "tenant_id": tenant_id,
        "drift_metrics": drift_metrics,
        "timestamp": datetime.now(timezone.utc).isoformat()
    })

async def publish_bias_alert(model_id: str, tenant_id: str, bias_metrics: Dict):
    """Publish bias alert."""
    await pipeline.publish_alert("bias_alerts", {
        "model_id": model_id,
        "tenant_id": tenant_id,
        "bias_metrics": bias_metrics,
        "timestamp": datetime.now(timezone.utc).isoformat()
    })