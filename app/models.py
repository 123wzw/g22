from sqlalchemy import Column, Integer, String, DateTime, LargeBinary, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class ShaderProgram(Base):
    __tablename__ = "shader_programs"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    current_version_id = Column(Integer, ForeignKey("shader_versions.id"), nullable=True)
    
    versions = relationship("ShaderVersion", back_populates="program", foreign_keys="ShaderVersion.program_id")
    current_version = relationship("ShaderVersion", foreign_keys=[current_version_id], post_update=True)


class ShaderVersion(Base):
    __tablename__ = "shader_versions"
    
    id = Column(Integer, primary_key=True, index=True)
    program_id = Column(Integer, ForeignKey("shader_programs.id"), nullable=False)
    version_number = Column(Integer, nullable=False)
    spirv_binary = Column(LargeBinary, nullable=False)
    entry_points = Column(Text, nullable=False)
    inputs = Column(Text, nullable=False)
    outputs = Column(Text, nullable=False)
    uniforms = Column(Text, nullable=False)
    storage_buffers = Column(Text, nullable=False)
    spirv_version = Column(String(50))
    generator = Column(String(255))
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    program = relationship("ShaderProgram", back_populates="versions", foreign_keys=[program_id])


class ShaderDeployment(Base):
    __tablename__ = "shader_deployments"
    
    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("shader_versions.id"), nullable=False)
    client_id = Column(String(255), index=True)
    status = Column(String(50), default="pending")
    deployed_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
