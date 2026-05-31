import json
from dataclasses import asdict
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid

from .config import settings
from .database import engine, Base, get_db
from .models import ShaderProgram, ShaderVersion
from .version_store import VersionStore
from .hot_reload import ws_manager, hot_reload_manager
from .dependency_analyzer import DependencyAnalyzer, dependency_analyzer
from . import schemas

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="API for managing OpenGL/Vulkan shader programs with hot-reload and version rollback capabilities"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Root"])
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "running"
    }


@app.post("/programs", response_model=schemas.ShaderProgramResponse, tags=["Programs"])
async def create_program(
    program_data: schemas.ShaderProgramCreate,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    existing = store.get_program_by_name(program_data.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Program with name '{program_data.name}' already exists"
        )
    return store.create_program(program_data.name, program_data.description)


@app.get("/programs", response_model=schemas.ProgramListResponse, tags=["Programs"])
async def list_programs(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    programs = store.list_programs(skip, limit)
    return {
        "programs": programs,
        "total": len(programs)
    }


@app.get("/programs/{program_id}", response_model=schemas.ShaderProgramResponse, tags=["Programs"])
async def get_program(
    program_id: int,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    program = store.get_program(program_id)
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Program {program_id} not found"
        )
    return program


@app.delete("/programs/{program_id}", tags=["Programs"])
async def delete_program(
    program_id: int,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    success = store.delete_program(program_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Program {program_id} not found"
        )
    return {"success": True, "message": f"Program {program_id} deleted"}


@app.post("/programs/{program_id}/upload", response_model=schemas.ShaderUploadResponse, tags=["Shader Upload"])
async def upload_shader(
    program_id: int,
    file: UploadFile = File(...),
    description: Optional[str] = None,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    program = store.get_program(program_id)
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Program {program_id} not found"
        )
    
    content = await file.read()
    
    if len(content) > settings.MAX_SHADER_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum size is {settings.MAX_SHADER_SIZE} bytes"
        )
    
    try:
        version = store.upload_new_version(program_id, content, description)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    metadata = store.get_version_metadata(version)
    
    return {
        "success": True,
        "program_id": program_id,
        "version_id": version.id,
        "version_number": version.version_number,
        "metadata": {
            "entry_points": json.loads(version.entry_points),
            "inputs": json.loads(version.inputs),
            "outputs": json.loads(version.outputs),
            "uniforms": json.loads(version.uniforms),
            "storage_buffers": json.loads(version.storage_buffers),
            "version": version.spirv_version,
            "generator": version.generator
        },
        "message": f"Shader version {version.version_number} uploaded successfully"
    }


@app.get("/programs/{program_id}/versions", response_model=schemas.VersionListResponse, tags=["Versions"])
async def list_versions(
    program_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    program = store.get_program(program_id)
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Program {program_id} not found"
        )
    
    versions = store.list_versions(program_id, skip, limit)
    
    formatted_versions = []
    for v in versions:
        formatted_versions.append({
            "id": v.id,
            "program_id": v.program_id,
            "version_number": v.version_number,
            "entry_points": json.loads(v.entry_points),
            "inputs": json.loads(v.inputs),
            "outputs": json.loads(v.outputs),
            "uniforms": json.loads(v.uniforms),
            "storage_buffers": json.loads(v.storage_buffers),
            "spirv_version": v.spirv_version,
            "generator": v.generator,
            "description": v.description,
            "created_at": v.created_at
        })
    
    return {
        "versions": formatted_versions,
        "total": len(formatted_versions)
    }


@app.get("/programs/{program_id}/versions/{version_number}", tags=["Versions"])
async def get_version(
    program_id: int,
    version_number: int,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    version = store.get_version_by_number(program_id, version_number)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version_number} not found for program {program_id}"
        )
    
    return {
        "id": version.id,
        "program_id": version.program_id,
        "version_number": version.version_number,
        "metadata": store.get_version_metadata(version)
    }


@app.get("/programs/{program_id}/current", tags=["Versions"])
async def get_current_version(
    program_id: int,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    version = store.get_current_version(program_id)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No current version found for program {program_id}"
        )
    
    return store.get_version_metadata(version)


@app.get("/programs/{program_id}/versions/{version_number}/download", tags=["Versions"])
async def download_shader(
    program_id: int,
    version_number: int,
    db: Session = Depends(get_db)
):
    from fastapi.responses import Response
    
    store = VersionStore(db)
    version = store.get_version_by_number(program_id, version_number)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version_number} not found for program {program_id}"
        )
    
    return Response(
        content=version.spirv_binary,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename=shader_v{version_number}.spv"}
    )


@app.post("/programs/{program_id}/rollback", response_model=schemas.RollbackResponse, tags=["Version Rollback"])
async def rollback_version(
    program_id: int,
    rollback_data: schemas.RollbackRequest,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    try:
        program = store.rollback_to_version(program_id, rollback_data.version_number)
        version = store.get_version_by_number(program_id, rollback_data.version_number)
        
        return {
            "success": True,
            "program_id": program_id,
            "new_version_id": program.current_version_id,
            "new_version_number": rollback_data.version_number,
            "message": f"Successfully rolled back to version {rollback_data.version_number}"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@app.post("/programs/{program_id}/hot-reload", response_model=schemas.HotReloadResponse, tags=["Hot Reload"])
async def trigger_hot_reload(
    program_id: int,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    version = store.get_current_version(program_id)
    
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No current version found for program {program_id}"
        )
    
    metadata = store.get_version_metadata(version)
    
    update_message = hot_reload_manager.create_update_message(
        program_id=program_id,
        version_id=version.id,
        version_number=version.version_number,
        spirv_binary=version.spirv_binary,
        metadata=metadata
    )
    
    await ws_manager.broadcast_to_program(program_id, update_message.to_json())
    
    clients = hot_reload_manager.get_subscribed_clients(program_id)
    
    return {
        "success": True,
        "program_id": program_id,
        "version_id": version.id,
        "clients_notified": len(clients),
        "message": f"Hot reload triggered. Notified {len(clients)} clients."
    }


@app.get("/ws/clients", tags=["WebSocket"])
async def list_clients():
    return hot_reload_manager.get_all_clients()


@app.get("/ws/clients/{client_id}", tags=["WebSocket"])
async def get_client_status(client_id: str):
    status = hot_reload_manager.get_client_status(client_id)
    if not status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client {client_id} not found"
        )
    return status


@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await ws_manager.connect(client_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            await ws_manager.handle_message(client_id, data)
    except WebSocketDisconnect:
        ws_manager.disconnect(client_id)
    except Exception as e:
        print(f"WebSocket error for client {client_id}: {e}")
        ws_manager.disconnect(client_id)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy"}


def _load_all_program_metadata(store: VersionStore, analyzer: DependencyAnalyzer):
    analyzer.clear()
    programs = store.list_programs(0, 10000)
    for prog in programs:
        version = store.get_current_version(prog.id)
        if version:
            metadata = store.get_version_metadata(version)
            analyzer.add_program(
                program_id=prog.id,
                program_name=prog.name,
                program_info={
                    "current_version_id": prog.current_version_id,
                    "description": prog.description
                },
                metadata=metadata
            )


@app.get("/dependency-graph", response_model=schemas.DependencyGraphResponse, tags=["Dependency Graph"])
async def get_dependency_graph(
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    analyzer = DependencyAnalyzer()
    _load_all_program_metadata(store, analyzer)
    graph = analyzer.analyze()
    return graph.to_dict()


@app.get("/programs/{program_id}/conflicts", tags=["Dependency Graph"])
async def get_program_conflicts(
    program_id: int,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    program = store.get_program(program_id)
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Program {program_id} not found"
        )

    analyzer = DependencyAnalyzer()
    _load_all_program_metadata(store, analyzer)
    graph = analyzer.analyze()

    program_conflicts = [
        c for c in graph.conflicts
        if program_id in c.program_ids
    ]

    return {
        "program_id": program_id,
        "program_name": program.name,
        "has_conflicts": len(program_conflicts) > 0,
        "conflict_count": len(program_conflicts),
        "error_count": sum(1 for c in program_conflicts if c.severity.value == "error"),
        "warning_count": sum(1 for c in program_conflicts if c.severity.value == "warning"),
        "conflicts": [asdict(c) for c in program_conflicts]
    }


@app.post("/programs/{program_id}/hot-reload/dry-run", response_model=schemas.HotReloadDryRunResponse, tags=["Hot Reload"])
async def hot_reload_dry_run(
    program_id: int,
    dry_run_data: Optional[schemas.HotReloadDryRunRequest] = None,
    db: Session = Depends(get_db)
):
    store = VersionStore(db)
    program = store.get_program(program_id)
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Program {program_id} not found"
        )

    version_number = None
    if dry_run_data and dry_run_data.version_number:
        version_number = dry_run_data.version_number

    if version_number:
        version = store.get_version_by_number(program_id, version_number)
        if not version:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Version {version_number} not found for program {program_id}"
            )
    else:
        version = store.get_current_version(program_id)
        if not version:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No current version found for program {program_id}"
            )

    new_metadata = store.get_version_metadata(version)

    analyzer = DependencyAnalyzer()
    _load_all_program_metadata(store, analyzer)

    all_programs = {}
    programs = store.list_programs(0, 10000)
    for prog in programs:
        v = store.get_current_version(prog.id)
        if v:
            all_programs[prog.id] = (
                prog.name,
                {"current_version_id": prog.current_version_id},
                store.get_version_metadata(v)
            )

    result = analyzer.predict_hot_reload_conflicts(
        target_program_id=program_id,
        new_metadata=new_metadata,
        all_programs=all_programs
    )

    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG
    )
