from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime


class ShaderProgramBase(BaseModel):
    name: str
    description: Optional[str] = None


class ShaderProgramCreate(ShaderProgramBase):
    pass


class ShaderProgramResponse(ShaderProgramBase):
    id: int
    created_at: datetime
    updated_at: datetime
    current_version_id: Optional[int] = None

    class Config:
        from_attributes = True


class ShaderVariable(BaseModel):
    name: str
    location: Optional[int] = None
    type: str = "unknown"
    binding: Optional[int] = None
    set: Optional[int] = None
    offset: Optional[int] = None
    size: Optional[int] = None


class ShaderEntryPoint(BaseModel):
    name: str
    execution_model: str
    interface: List[str] = []


class ShaderMetadata(BaseModel):
    entry_points: List[ShaderEntryPoint] = []
    inputs: List[ShaderVariable] = []
    outputs: List[ShaderVariable] = []
    uniforms: List[ShaderVariable] = []
    storage_buffers: List[ShaderVariable] = []
    version: str = "1.0"
    generator: str = "unknown"


class ShaderVersionBase(BaseModel):
    description: Optional[str] = None


class ShaderVersionResponse(BaseModel):
    id: int
    program_id: int
    version_number: int
    entry_points: List[ShaderEntryPoint]
    inputs: List[ShaderVariable]
    outputs: List[ShaderVariable]
    uniforms: List[ShaderVariable]
    storage_buffers: List[ShaderVariable]
    spirv_version: str
    generator: str
    description: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ShaderUploadResponse(BaseModel):
    success: bool
    program_id: int
    version_id: int
    version_number: int
    metadata: ShaderMetadata
    message: str


class RollbackRequest(BaseModel):
    version_number: int


class RollbackResponse(BaseModel):
    success: bool
    program_id: int
    new_version_id: int
    new_version_number: int
    message: str


class HotReloadRequest(BaseModel):
    program_id: int


class HotReloadResponse(BaseModel):
    success: bool
    program_id: int
    version_id: int
    clients_notified: int
    message: str


class ProgramListResponse(BaseModel):
    programs: List[ShaderProgramResponse]
    total: int


class VersionListResponse(BaseModel):
    versions: List[ShaderVersionResponse]
    total: int


class ClientStatusResponse(BaseModel):
    client_id: str
    subscribed_programs: List[int]
    last_seen: str


class ErrorResponse(BaseModel):
    detail: str


class HotReloadDryRunRequest(BaseModel):
    program_id: int
    version_number: Optional[int] = None


class ConflictDetailResponse(BaseModel):
    conflict_type: str
    severity: str
    description: str
    program_ids: List[int]
    binding: Optional[int] = None
    descriptor_set: Optional[int] = None
    variable_name: Optional[str] = None
    details: Dict[str, Any] = {}


class GraphNodeResponse(BaseModel):
    id: int
    name: str
    has_conflict: bool
    conflict_types: List[str] = []
    current_version: Optional[int] = None
    entry_points: List[str] = []
    highlight: str = "normal"


class GraphEdgeResponse(BaseModel):
    source: int
    target: int
    edge_type: str
    label: str = ""
    conflicts: List[ConflictDetailResponse] = []


class DependencyGraphResponse(BaseModel):
    nodes: List[GraphNodeResponse]
    edges: List[GraphEdgeResponse]
    conflicts: List[ConflictDetailResponse]
    summary: Dict[str, Any]


class HotReloadDryRunResponse(BaseModel):
    program_id: int
    dry_run: bool
    would_introduce_conflicts: bool
    new_conflict_count: int
    error_count: int
    warning_count: int
    conflicts: List[ConflictDetailResponse]
    safe_to_update: bool
    original_binding_summary: List[Dict[str, Any]]
    new_binding_summary: List[Dict[str, Any]]
    binding_changes: Dict[str, Any]
