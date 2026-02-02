"""
Logging Configuration with Python Decorators
=============================================
Comprehensive logging using decorators for:
- Function call tracing
- Audit logging for compliance
- Performance metrics
- Error tracking
"""
from loguru import logger
import sys
import time
from functools import wraps
from typing import Callable, Any, Optional
from datetime import datetime
import json

# Configure loguru with custom format
LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)


def configure_logging(log_level: str = "INFO", log_file: Optional[str] = None):
    """
    Configure application logging
    
    Args:
        log_level: Minimum log level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional file path for log output
    """
    # Remove default handler
    logger.remove()
    
    # Add stdout handler with custom format
    logger.add(
        sys.stdout,
        format=LOG_FORMAT,
        level=log_level,
        colorize=True
    )
    
    # Add file handler if specified
    if log_file:
        logger.add(
            log_file,
            format=LOG_FORMAT,
            level=log_level,
            rotation="10 MB",
            retention="7 days",
            compression="zip"
        )
    
    # Add structured JSON logs for production
    logger.add(
        "logs/medsecure_{time:YYYY-MM-DD}.json",
        format="{message}",
        level="INFO",
        rotation="1 day",
        retention="30 days",
        serialize=True
    )
    
    logger.info("Logging configured successfully")


def log_call(func: Callable) -> Callable:
    """
    Decorator for logging function calls with timing
    
    Usage:
        @log_call
        def my_function(arg1, arg2):
            return result
    """
    @wraps(func)
    def sync_wrapper(*args, **kwargs) -> Any:
        func_name = f"{func.__module__}.{func.__name__}"
        
        # Log function entry
        logger.debug(f"Entering {func_name}")
        
        start_time = time.perf_counter()
        try:
            result = func(*args, **kwargs)
            elapsed = (time.perf_counter() - start_time) * 1000
            
            logger.info(
                f"Completed {func_name} in {elapsed:.2f}ms"
            )
            return result
            
        except Exception as e:
            elapsed = (time.perf_counter() - start_time) * 1000
            logger.error(
                f"Error in {func_name} after {elapsed:.2f}ms: {str(e)}"
            )
            raise
    
    @wraps(func)
    async def async_wrapper(*args, **kwargs) -> Any:
        func_name = f"{func.__module__}.{func.__name__}"
        
        logger.debug(f"Entering async {func_name}")
        
        start_time = time.perf_counter()
        try:
            result = await func(*args, **kwargs)
            elapsed = (time.perf_counter() - start_time) * 1000
            
            logger.info(
                f"Completed async {func_name} in {elapsed:.2f}ms"
            )
            return result
            
        except Exception as e:
            elapsed = (time.perf_counter() - start_time) * 1000
            logger.error(
                f"Error in async {func_name} after {elapsed:.2f}ms: {str(e)}"
            )
            raise
    
    # Return appropriate wrapper based on function type
    import asyncio
    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    return sync_wrapper


def audit_log(action: str, resource_type: str = "document"):
    """
    Decorator for audit logging (HIPAA compliance)
    
    Usage:
        @audit_log(action="read", resource_type="patient_record")
        def get_patient_data(patient_id):
            return data
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> Any:
            timestamp = datetime.utcnow().isoformat()
            func_name = func.__name__
            
            # Create audit entry
            audit_entry = {
                "timestamp": timestamp,
                "action": action,
                "resource_type": resource_type,
                "function": func_name,
                "status": "initiated"
            }
            
            try:
                result = func(*args, **kwargs)
                audit_entry["status"] = "success"
                
                # Log audit entry
                logger.bind(audit=True).info(
                    f"AUDIT: {action} on {resource_type} - {func_name} - SUCCESS"
                )
                
                return result
                
            except Exception as e:
                audit_entry["status"] = "failure"
                audit_entry["error"] = str(e)
                
                logger.bind(audit=True).warning(
                    f"AUDIT: {action} on {resource_type} - {func_name} - FAILURE: {str(e)}"
                )
                raise
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            timestamp = datetime.utcnow().isoformat()
            func_name = func.__name__
            
            try:
                result = await func(*args, **kwargs)
                
                logger.bind(audit=True).info(
                    f"AUDIT: {action} on {resource_type} - {func_name} - SUCCESS"
                )
                
                return result
                
            except Exception as e:
                logger.bind(audit=True).warning(
                    f"AUDIT: {action} on {resource_type} - {func_name} - FAILURE: {str(e)}"
                )
                raise
        
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    return decorator


def log_sensitive_operation(operation_type: str):
    """
    Decorator for logging sensitive operations with extra detail
    Used for PII access, encryption operations, etc.
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            logger.bind(sensitive=True).info(
                f"SENSITIVE OPERATION: {operation_type} - {func.__name__} initiated"
            )
            
            try:
                result = func(*args, **kwargs)
                logger.bind(sensitive=True).info(
                    f"SENSITIVE OPERATION: {operation_type} - {func.__name__} completed"
                )
                return result
            except Exception as e:
                logger.bind(sensitive=True).error(
                    f"SENSITIVE OPERATION: {operation_type} - {func.__name__} failed: {str(e)}"
                )
                raise
        
        return wrapper
    return decorator


def performance_monitor(threshold_ms: float = 1000.0):
    """
    Decorator for monitoring function performance
    Logs warning if execution exceeds threshold
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            start_time = time.perf_counter()
            result = func(*args, **kwargs)
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            
            if elapsed_ms > threshold_ms:
                logger.warning(
                    f"PERFORMANCE: {func.__name__} took {elapsed_ms:.2f}ms "
                    f"(threshold: {threshold_ms}ms)"
                )
            
            return result
        return wrapper
    return decorator


# Export logger for direct use
__all__ = [
    "logger",
    "configure_logging",
    "log_call",
    "audit_log",
    "log_sensitive_operation",
    "performance_monitor"
]
