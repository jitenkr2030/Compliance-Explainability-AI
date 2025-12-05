"""
API Rate Limiting for multi-tenant management.
Implements Redis-based rate limiting with flexible strategies.
"""
import asyncio
import time
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from collections import defaultdict
import redis.asyncio as redis
from fastapi import Request, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("shared.rate_limiting")

class RateLimitConfig:
    """Rate limiting configuration per tenant."""
    
    def __init__(
        self,
        requests_per_minute: int = 1000,
        requests_per_hour: int = 10000,
        requests_per_day: int = 100000,
        burst_limit: int = 50,
        premium_tier_multiplier: float = 2.0
    ):
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        self.requests_per_day = requests_per_day
        self.burst_limit = burst_limit
        self.premium_tier_multiplier = premium_tier_multiplier

class RateLimitManager:
    """Manages rate limiting using Redis."""
    
    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self.redis = None
        self.tenant_configs: Dict[str, RateLimitConfig] = {}
        
    async def connect(self):
        """Connect to Redis."""
        self.redis = redis.from_url(self.redis_url, decode_responses=True)
        await self.redis.ping()
        logger.info("Connected to Redis for rate limiting")
        
    def set_tenant_config(self, tenant_id: str, tier: str):
        """Set rate limit config based on tenant tier."""
        base_config = RateLimitConfig()
        
        tier_multipliers = {
            "free": 0.1,
            "starter": 1.0,
            "professional": 2.0,
            "enterprise": 5.0,
            "white_label": 3.0
        }
        
        multiplier = tier_multipliers.get(tier, 1.0)
        
        config = RateLimitConfig(
            requests_per_minute=int(base_config.requests_per_minute * multiplier),
            requests_per_hour=int(base_config.requests_per_hour * multiplier),
            requests_per_day=int(base_config.requests_per_day * multiplier),
            burst_limit=int(base_config.burst_limit * multiplier),
            premium_tier_multiplier=multiplier
        )
        
        self.tenant_configs[tenant_id] = config
        logger.info(f"Set rate limit config for tenant {tenant_id} (tier: {tier})")
        
    async def check_rate_limit(
        self,
        tenant_id: str,
        endpoint: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Check if request is within rate limits."""
        if not self.redis:
            raise RuntimeError("Redis not connected")
            
        config = self.tenant_configs.get(tenant_id, RateLimitConfig())
        
        # Get current time windows
        now = time.time()
        minute_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 60)}"
        hour_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 3600)}"
        day_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 86400)}"
        
        # Check minute limit
        minute_count = await self.redis.get(minute_key)
        if minute_count is not None and int(minute_count) >= config.requests_per_minute:
            return {
                "allowed": False,
                "reason": "minute_rate_limit",
                "limit": config.requests_per_minute,
                "reset_time": (int(now // 60) + 1) * 60
            }
        
        # Check hour limit
        hour_count = await self.redis.get(hour_key)
        if hour_count is not None and int(hour_count) >= config.requests_per_hour:
            return {
                "allowed": False,
                "reason": "hour_rate_limit",
                "limit": config.requests_per_hour,
                "reset_time": (int(now // 3600) + 1) * 3600
            }
        
        # Check day limit
        day_count = await self.redis.get(day_key)
        if day_count is not None and int(day_count) >= config.requests_per_day:
            return {
                "allowed": False,
                "reason": "day_rate_limit",
                "limit": config.requests_per_day,
                "reset_time": (int(now // 86400) + 1) * 86400
            }
        
        # Allow request
        return {"allowed": True}
    
    async def increment_usage(
        self,
        tenant_id: str,
        endpoint: str,
        user_id: Optional[str] = None
    ):
        """Increment usage counters."""
        if not self.redis:
            return
            
        now = time.time()
        
        # Increment counters with expiration
        minute_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 60)}"
        hour_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 3600)}"
        day_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 86400)}"
        
        pipeline = self.redis.pipeline()
        
        # Increment counters
        pipeline.incr(minute_key)
        pipeline.incr(hour_key)
        pipeline.incr(day_key)
        
        # Set expirations
        pipeline.expire(minute_key, 60)
        pipeline.expire(hour_key, 3600)
        pipeline.expire(day_key, 86400)
        
        # User-level tracking (optional)
        if user_id:
            user_key = f"rate_limit:user:{user_id}:{int(now // 3600)}"
            pipeline.incr(user_key)
            pipeline.expire(user_key, 3600)
            
        await pipeline.execute()
        
    async def get_usage_stats(self, tenant_id: str, endpoint: str) -> Dict[str, Any]:
        """Get current usage statistics."""
        if not self.redis:
            return {}
            
        now = time.time()
        
        minute_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 60)}"
        hour_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 3600)}"
        day_key = f"rate_limit:{tenant_id}:{endpoint}:{int(now // 86400)}"
        
        config = self.tenant_configs.get(tenant_id, RateLimitConfig())
        
        pipeline = self.redis.pipeline()
        pipeline.get(minute_key)
        pipeline.get(hour_key)
        pipeline.get(day_key)
        pipeline.ttl(minute_key)
        pipeline.ttl(hour_key)
        pipeline.ttl(day_key)
        
        results = await pipeline.execute()
        
        return {
            "current_minute": int(results[0] or 0),
            "current_hour": int(results[1] or 0),
            "current_day": int(results[2] or 0),
            "limit_minute": config.requests_per_minute,
            "limit_hour": config.requests_per_hour,
            "limit_day": config.requests_per_day,
            "reset_minute": results[3],
            "reset_hour": results[4],
            "reset_day": results[5]
        }
    
    async def reset_tenant_limit(self, tenant_id: str, endpoint: str = None):
        """Reset rate limit for a tenant."""
        if not self.redis:
            return
            
        pattern = f"rate_limit:{tenant_id}:{endpoint or '*'}:*"
        keys = await self.redis.keys(pattern)
        
        if keys:
            await self.redis.delete(*keys)
            logger.info(f"Reset rate limits for tenant {tenant_id}")
            
    async def get_top_usage_tenants(self, hours: int = 24, limit: int = 10) -> List[Dict[str, Any]]:
        """Get top usage tenants in the last N hours."""
        if not self.redis:
            return []
            
        now = time.time()
        hour_key_time = int(now // 3600)
        
        # Get all hour keys from the last N hours
        pattern = "rate_limit:*:*:{}"
        all_tenants = defaultdict(int)
        
        for i in range(hours):
            key_time = hour_key_time - i
            keys = await self.redis.keys(pattern.format(key_time))
            
            for key in keys:
                # Parse key: rate_limit:tenant_id:endpoint:timestamp
                parts = key.split(":")
                if len(parts) >= 4:
                    tenant_id = parts[1]
                    try:
                        usage = await self.redis.get(key)
                        all_tenants[tenant_id] += int(usage or 0)
                    except:
                        pass
        
        # Sort by usage and return top N
        sorted_tenants = sorted(all_tenants.items(), key=lambda x: x[1], reverse=True)
        
        return [
            {"tenant_id": tenant_id, "usage": usage}
            for tenant_id, usage in sorted_tenants[:limit]
        ]

# Global rate limiter instance
rate_limiter = RateLimitManager()

async def init_rate_limiter():
    """Initialize the rate limiter."""
    await rate_limiter.connect()
    return rate_limiter

# Middleware for FastAPI
class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware for FastAPI."""
    
    def __init__(self, app, rate_limiter: RateLimitManager):
        super().__init__(app)
        self.rate_limiter = rate_limiter
        
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks and docs
        if request.url.path in ["/health", "/docs", "/openapi.json", "/"]:
            response = await call_next(request)
            return response
        
        # Get tenant info from headers or JWT
        tenant_id = self._extract_tenant_id(request)
        user_id = self._extract_user_id(request)
        
        if not tenant_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Tenant identification required"
            )
        
        # Check rate limits
        endpoint = request.url.path
        limit_check = await self.rate_limiter.check_rate_limit(
            tenant_id, endpoint, user_id
        )
        
        if not limit_check["allowed"]:
            logger.warning(
                f"Rate limit exceeded for tenant {tenant_id} on {endpoint}: "
                f"{limit_check['reason']}"
            )
            
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": "Rate limit exceeded",
                    "reason": limit_check["reason"],
                    "limit": limit_check["limit"],
                    "reset_time": limit_check["reset_time"]
                }
            )
        
        # Increment usage
        await self.rate_limiter.increment_usage(tenant_id, endpoint, user_id)
        
        # Continue with request
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(limit_check.get("limit", "unknown"))
        response.headers["X-RateLimit-Remaining"] = "1"  # Simplified
        
        return response
    
    def _extract_tenant_id(self, request: Request) -> Optional[str]:
        """Extract tenant ID from request."""
        # Try X-Tenant-ID header
        tenant_id = request.headers.get("X-Tenant-ID")
        if tenant_id:
            return tenant_id
            
        # Try JWT token (simplified)
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            # In real implementation, decode JWT and extract tenant_id
            return "tenant_from_jwt"  # Simplified
            
        return None
    
    def _extract_user_id(self, request: Request) -> Optional[str]:
        """Extract user ID from request."""
        # Try X-User-ID header
        user_id = request.headers.get("X-User-ID")
        if user_id:
            return user_id
            
        # Try JWT token (simplified)
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            return "user_from_jwt"  # Simplified
            
        return None

# Rate limit decorator for endpoints
def rate_limit(tenant_tier: str = "starter"):
    """Decorator for rate limiting specific endpoints."""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # This would be implemented with proper FastAPI dependency injection
            return await func(*args, **kwargs)
        return wrapper
    return decorator

# Usage analytics
class UsageAnalytics:
    """Track API usage analytics."""
    
    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self.redis = None
        
    async def connect(self):
        self.redis = redis.from_url(self.redis_url, decode_responses=True)
        
    async def track_endpoint_usage(
        self,
        tenant_id: str,
        endpoint: str,
        method: str,
        status_code: int,
        response_time_ms: int
    ):
        """Track endpoint usage for analytics."""
        if not self.redis:
            return
            
        now = datetime.utcnow()
        date_key = now.strftime("%Y-%m-%d")
        hour_key = now.strftime("%Y-%m-%d-%H")
        
        # Track by date
        daily_key = f"analytics:daily:{date_key}:{tenant_id}:{endpoint}:{method}"
        
        pipeline = self.redis.pipeline()
        pipeline.incr(f"{daily_key}:requests")
        pipeline.incr(f"{daily_key}:responses:{status_code}")
        pipeline.incrbyfloat(f"{daily_key}:response_time", response_time_ms)
        pipeline.expire(daily_key, 86400 * 30)  # Keep for 30 days
        
        # Track by hour
        hourly_key = f"analytics:hourly:{hour_key}:{tenant_id}:{endpoint}:{method}"
        pipeline.incr(f"{hourly_key}:requests")
        pipeline.incr(f"{hourly_key}:responses:{status_code}")
        pipeline.expire(hourly_key, 86400 * 7)  # Keep for 7 days
        
        await pipeline.execute()
        
    async def get_tenant_usage_report(
        self,
        tenant_id: str,
        days: int = 7
    ) -> Dict[str, Any]:
        """Get usage report for a tenant."""
        if not self.redis:
            return {}
            
        report = {
            "tenant_id": tenant_id,
            "period_days": days,
            "total_requests": 0,
            "endpoints": {},
            "average_response_time": 0,
            "error_rate": 0
        }
        
        # This would aggregate data from Redis keys
        # Implementation simplified for demo
        
        return report

# Global analytics instance
analytics = UsageAnalytics()

async def init_analytics():
    """Initialize usage analytics."""
    await analytics.connect()
    return analytics