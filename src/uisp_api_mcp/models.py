"""UISP API data models."""

from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from pydantic import BaseModel, Field


# Server Models
class ServerStatus(BaseModel):
    """Server status information."""
    version: str
    updateAvailable: Optional[bool] = None
    latestVersion: Optional[str] = None
    hostname: Optional[str] = None
    uplinkConnectionStatus: Optional[str] = None
    features: Optional[Dict[str, bool]] = None


class License(BaseModel):
    """License information."""
    key: Optional[str] = None
    type: Optional[str] = None
    seats: Optional[int] = None
    expirationDate: Optional[datetime] = None
    status: Optional[str] = None
    

# Site Models
class Site(BaseModel):
    """Site information."""
    id: str = Field(..., alias="_id")
    identification: Optional[Dict[str, Any]] = None
    description: Optional[Dict[str, Any]] = None
    qos: Optional[Dict[str, Any]] = None
    ucrm: Optional[Dict[str, Any]] = None
    
    model_config = {"populate_by_name": True}


class SitesResult(BaseModel):
    """Sites list result."""
    sites: List[Site]
    totalCount: int


class SiteDetails(BaseModel):
    """Detailed site information."""
    id: str = Field(..., alias="_id")
    identification: Optional[Dict[str, Any]] = None
    description: Optional[Dict[str, Any]] = None
    qos: Optional[Dict[str, Any]] = None
    ucrm: Optional[Dict[str, Any]] = None
    devices: Optional[List[Dict[str, Any]]] = None
    statistics: Optional[Dict[str, Any]] = None
    
    model_config = {"populate_by_name": True}


# Device Models
class Device(BaseModel):
    """Device information."""
    id: str = Field(..., alias="_id")
    identification: Optional[Dict[str, Any]] = None
    overview: Optional[Dict[str, Any]] = None
    ipAddress: Optional[str] = None
    mode: Optional[str] = None
    type: Optional[str] = None
    role: Optional[str] = None
    authorized: Optional[bool] = None
    site: Optional[Dict[str, Any]] = None
    
    model_config = {"populate_by_name": True}


class DevicesResult(BaseModel):
    """Devices list result."""
    devices: List[Device]
    totalCount: int


class DeviceDetails(BaseModel):
    """Detailed device information."""
    id: str = Field(..., alias="_id")
    identification: Optional[Dict[str, Any]] = None
    overview: Optional[Dict[str, Any]] = None
    ipAddress: Optional[str] = None
    mode: Optional[str] = None
    type: Optional[str] = None
    role: Optional[str] = None
    authorized: Optional[bool] = None
    site: Optional[Dict[str, Any]] = None
    interfaces: Optional[List[Dict[str, Any]]] = None
    attributes: Optional[Dict[str, Any]] = None
    firmware: Optional[Dict[str, Any]] = None
    
    model_config = {"populate_by_name": True}


class DeviceStatistics(BaseModel):
    """Device statistics."""
    deviceId: str
    interval: str
    period: str
    cpu: Optional[List[Dict[str, Any]]] = None
    ram: Optional[List[Dict[str, Any]]] = None
    ping: Optional[List[Dict[str, Any]]] = None
    errors: Optional[List[Dict[str, Any]]] = None
    interfaces: Optional[List[Dict[str, Any]]] = None


# User Models  
class User(BaseModel):
    """User information."""
    id: str
    username: str
    email: Optional[str] = None
    profile: Optional[Dict[str, Any]] = None
    groups: Optional[List[str]] = None
    role: Optional[str] = None
    lastLoginTimestamp: Optional[datetime] = None
    lastSeenTimestamp: Optional[datetime] = None
    presentInNms: Optional[bool] = None
    presentInUnms: Optional[bool] = None
    presentInUcrm: Optional[bool] = None
    ucrmUserId: Optional[str] = None
    isActive: Optional[bool] = None
    isSso: Optional[bool] = None
    
    
class UsersResult(BaseModel):
    """Users list result."""
    users: List[User]
    totalCount: int


# Log Models
class LogEntry(BaseModel):
    """Log entry."""
    id: str
    timestamp: datetime
    level: str
    tag: str
    message: str
    device: Optional[Dict[str, Any]] = None
    site: Optional[Dict[str, Any]] = None
    user: Optional[Dict[str, Any]] = None
    extra: Optional[Dict[str, Any]] = None


class LogsResult(BaseModel):
    """Logs query result."""
    items: List[LogEntry]
    total: int


# Outage Models
class Outage(BaseModel):
    """Outage information."""
    id: str
    device: Optional[Dict[str, Any]] = None
    site: Optional[Dict[str, Any]] = None
    type: str
    startTimestamp: datetime
    endTimestamp: Optional[datetime] = None
    duration: Optional[int] = None


class OutagesResult(BaseModel):
    """Outages query result."""
    items: List[Outage]
    total: int
    

# Task Models
class Task(BaseModel):
    """Task information."""
    id: str
    type: str
    status: str
    startTimestamp: datetime
    endTimestamp: Optional[datetime] = None
    progress: Optional[float] = None
    user: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class TasksResult(BaseModel):
    """Tasks query result."""
    items: List[Task]
    total: int


# Discovery Models
class DiscoveryDevice(BaseModel):
    """Discovered device."""
    id: str
    ipAddress: str
    macAddress: Optional[str] = None
    hostname: Optional[str] = None
    model: Optional[str] = None
    firmwareVersion: Optional[str] = None
    type: Optional[str] = None
    authorized: bool = False


class DiscoveryResult(BaseModel):
    """Discovery result."""
    id: str
    status: str
    startTimestamp: datetime
    endTimestamp: Optional[datetime] = None
    devices: List[DiscoveryDevice]
    totalCount: int


# Data Link Models
class DataLink(BaseModel):
    """Data link between devices."""
    id: str
    from_: Dict[str, Any] = Field(..., alias="from")
    to: Dict[str, Any]
    type: Optional[str] = None
    frequency: Optional[int] = None
    
    model_config = {"populate_by_name": True}


class DataLinksResult(BaseModel):
    """Data links result."""
    dataLinks: List[DataLink]
    totalCount: int