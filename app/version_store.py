import json
import logging
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from datetime import datetime

from .models import ShaderProgram, ShaderVersion, ShaderDeployment
from .spirv_parser import SPIRVMetadata, SPIRVParser, SPIRVParseError

logger = logging.getLogger(__name__)

MAX_COMMIT_RETRIES = 5
RETRY_DELAY = 0.1


def safe_commit(db: Session) -> bool:
    for attempt in range(MAX_COMMIT_RETRIES):
        try:
            db.commit()
            return True
        except OperationalError as e:
            if "database is locked" in str(e).lower() and attempt < MAX_COMMIT_RETRIES - 1:
                import time
                delay = RETRY_DELAY * (2 ** attempt)
                logger.warning(f"Database locked during commit, retrying in {delay:.2f}s (attempt {attempt + 1}/{MAX_COMMIT_RETRIES})")
                db.rollback()
                time.sleep(delay)
            else:
                logger.error(f"Commit failed after {attempt + 1} attempts: {e}")
                db.rollback()
                raise
        except SQLAlchemyError as e:
            logger.error(f"Commit error: {e}")
            db.rollback()
            raise
    return False


class VersionStore:
    def __init__(self, db: Session):
        self.db = db

    def _safe_commit(self):
        safe_commit(self.db)

    def create_program(self, name: str, description: Optional[str] = None) -> ShaderProgram:
        try:
            program = ShaderProgram(name=name, description=description)
            self.db.add(program)
            self._safe_commit()
            self.db.refresh(program)
            return program
        except SQLAlchemyError as e:
            logger.error(f"Failed to create program: {e}")
            self.db.rollback()
            raise

    def get_program(self, program_id: int) -> Optional[ShaderProgram]:
        try:
            return self.db.query(ShaderProgram).filter(ShaderProgram.id == program_id).first()
        except SQLAlchemyError as e:
            logger.error(f"Failed to get program {program_id}: {e}")
            raise

    def get_program_by_name(self, name: str) -> Optional[ShaderProgram]:
        try:
            return self.db.query(ShaderProgram).filter(ShaderProgram.name == name).first()
        except SQLAlchemyError as e:
            logger.error(f"Failed to get program by name {name}: {e}")
            raise

    def list_programs(self, skip: int = 0, limit: int = 100) -> List[ShaderProgram]:
        try:
            return self.db.query(ShaderProgram).offset(skip).limit(limit).all()
        except SQLAlchemyError as e:
            logger.error(f"Failed to list programs: {e}")
            raise

    def upload_new_version(
        self,
        program_id: int,
        spirv_data: bytes,
        description: Optional[str] = None
    ) -> ShaderVersion:
        try:
            program = self.get_program(program_id)
            if not program:
                raise ValueError(f"Program with id {program_id} not found")

            try:
                parser = SPIRVParser()
                metadata = parser.parse(spirv_data)
            except SPIRVParseError as e:
                raise ValueError(f"Failed to parse SPIR-V: {e}")
            except Exception as e:
                logger.error(f"SPIR-V parse error: {e}")
                raise ValueError(f"Invalid SPIR-V binary: {e}")

            for attempt in range(MAX_COMMIT_RETRIES):
                try:
                    self.db.refresh(program)
                    
                    max_version = self.db.query(ShaderVersion).filter(
                        ShaderVersion.program_id == program_id
                    ).count() + 1

                    version = ShaderVersion(
                        program_id=program_id,
                        version_number=max_version,
                        spirv_binary=spirv_data,
                        entry_points=json.dumps([ep.__dict__ for ep in metadata.entry_points]),
                        inputs=json.dumps([v.__dict__ for v in metadata.inputs]),
                        outputs=json.dumps([v.__dict__ for v in metadata.outputs]),
                        uniforms=json.dumps([v.__dict__ for v in metadata.uniforms]),
                        storage_buffers=json.dumps([v.__dict__ for v in metadata.storage_buffers]),
                        spirv_version=metadata.version,
                        generator=metadata.generator,
                        description=description
                    )

                    self.db.add(version)
                    self.db.flush()

                    if program.current_version_id is None:
                        program.current_version_id = version.id

                    program.updated_at = datetime.utcnow()
                    
                    self._safe_commit()
                    self.db.refresh(version)
                    
                    return version
                    
                except OperationalError as e:
                    if "database is locked" in str(e).lower() and attempt < MAX_COMMIT_RETRIES - 1:
                        import time
                        delay = RETRY_DELAY * (2 ** attempt)
                        logger.warning(f"Database locked during upload, retrying in {delay:.2f}s (attempt {attempt + 1}/{MAX_COMMIT_RETRIES})")
                        self.db.rollback()
                        time.sleep(delay)
                    else:
                        raise
                    
            raise RuntimeError("Failed to upload version after max retries")
            
        except SQLAlchemyError as e:
            logger.error(f"Failed to upload version: {e}")
            self.db.rollback()
            raise

    def get_version(self, version_id: int) -> Optional[ShaderVersion]:
        try:
            return self.db.query(ShaderVersion).filter(ShaderVersion.id == version_id).first()
        except SQLAlchemyError as e:
            logger.error(f"Failed to get version {version_id}: {e}")
            raise

    def get_version_by_number(self, program_id: int, version_number: int) -> Optional[ShaderVersion]:
        try:
            return self.db.query(ShaderVersion).filter(
                ShaderVersion.program_id == program_id,
                ShaderVersion.version_number == version_number
            ).first()
        except SQLAlchemyError as e:
            logger.error(f"Failed to get version {version_number} for program {program_id}: {e}")
            raise

    def list_versions(self, program_id: int, skip: int = 0, limit: int = 100) -> List[ShaderVersion]:
        try:
            return self.db.query(ShaderVersion).filter(
                ShaderVersion.program_id == program_id
            ).order_by(ShaderVersion.version_number.desc()).offset(skip).limit(limit).all()
        except SQLAlchemyError as e:
            logger.error(f"Failed to list versions for program {program_id}: {e}")
            raise

    def rollback_to_version(self, program_id: int, version_number: int) -> ShaderProgram:
        try:
            program = self.get_program(program_id)
            if not program:
                raise ValueError(f"Program with id {program_id} not found")

            version = self.get_version_by_number(program_id, version_number)
            if not version:
                raise ValueError(f"Version {version_number} not found for program {program_id}")

            for attempt in range(MAX_COMMIT_RETRIES):
                try:
                    self.db.refresh(program)
                    program.current_version_id = version.id
                    program.updated_at = datetime.utcnow()
                    self._safe_commit()
                    self.db.refresh(program)
                    return program
                except OperationalError as e:
                    if "database is locked" in str(e).lower() and attempt < MAX_COMMIT_RETRIES - 1:
                        import time
                        delay = RETRY_DELAY * (2 ** attempt)
                        logger.warning(f"Database locked during rollback, retrying in {delay:.2f}s (attempt {attempt + 1}/{MAX_COMMIT_RETRIES})")
                        self.db.rollback()
                        time.sleep(delay)
                    else:
                        raise
                    
            raise RuntimeError("Failed to rollback version after max retries")
            
        except SQLAlchemyError as e:
            logger.error(f"Failed to rollback version: {e}")
            self.db.rollback()
            raise

    def get_current_version(self, program_id: int) -> Optional[ShaderVersion]:
        try:
            program = self.get_program(program_id)
            if not program or not program.current_version_id:
                return None
            return self.get_version(program.current_version_id)
        except SQLAlchemyError as e:
            logger.error(f"Failed to get current version for program {program_id}: {e}")
            raise

    def get_version_metadata(self, version: ShaderVersion) -> Dict[str, Any]:
        try:
            return {
                "id": version.id,
                "program_id": version.program_id,
                "version_number": version.version_number,
                "entry_points": json.loads(version.entry_points),
                "inputs": json.loads(version.inputs),
                "outputs": json.loads(version.outputs),
                "uniforms": json.loads(version.uniforms),
                "storage_buffers": json.loads(version.storage_buffers),
                "spirv_version": version.spirv_version,
                "generator": version.generator,
                "description": version.description,
                "created_at": version.created_at.isoformat() if version.created_at else None
            }
        except (json.JSONDecodeError, AttributeError) as e:
            logger.error(f"Failed to get version metadata: {e}")
            raise

    def delete_program(self, program_id: int) -> bool:
        try:
            program = self.get_program(program_id)
            if not program:
                return False
            
            for attempt in range(MAX_COMMIT_RETRIES):
                try:
                    self.db.query(ShaderVersion).filter(ShaderVersion.program_id == program_id).delete()
                    self.db.delete(program)
                    self._safe_commit()
                    return True
                except OperationalError as e:
                    if "database is locked" in str(e).lower() and attempt < MAX_COMMIT_RETRIES - 1:
                        import time
                        delay = RETRY_DELAY * (2 ** attempt)
                        logger.warning(f"Database locked during delete, retrying in {delay:.2f}s (attempt {attempt + 1}/{MAX_COMMIT_RETRIES})")
                        self.db.rollback()
                        time.sleep(delay)
                    else:
                        raise
                    
            return False
            
        except SQLAlchemyError as e:
            logger.error(f"Failed to delete program {program_id}: {e}")
            self.db.rollback()
            raise

    def delete_version(self, version_id: int) -> bool:
        try:
            version = self.get_version(version_id)
            if not version:
                return False
            
            for attempt in range(MAX_COMMIT_RETRIES):
                try:
                    self.db.refresh(version)
                    program = self.get_program(version.program_id)
                    if program and program.current_version_id == version_id:
                        versions = self.list_versions(version.program_id)
                        if len(versions) > 1:
                            for v in versions:
                                if v.id != version_id:
                                    program.current_version_id = v.id
                                    break
                        else:
                            program.current_version_id = None
                    
                    self.db.delete(version)
                    self._safe_commit()
                    return True
                except OperationalError as e:
                    if "database is locked" in str(e).lower() and attempt < MAX_COMMIT_RETRIES - 1:
                        import time
                        delay = RETRY_DELAY * (2 ** attempt)
                        logger.warning(f"Database locked during version delete, retrying in {delay:.2f}s (attempt {attempt + 1}/{MAX_COMMIT_RETRIES})")
                        self.db.rollback()
                        time.sleep(delay)
                    else:
                        raise
                    
            return False
            
        except SQLAlchemyError as e:
            logger.error(f"Failed to delete version {version_id}: {e}")
            self.db.rollback()
            raise

    def create_deployment(self, version_id: int, client_id: str) -> ShaderDeployment:
        try:
            deployment = ShaderDeployment(
                version_id=version_id,
                client_id=client_id,
                status="pending"
            )
            self.db.add(deployment)
            self._safe_commit()
            self.db.refresh(deployment)
            return deployment
        except SQLAlchemyError as e:
            logger.error(f"Failed to create deployment: {e}")
            self.db.rollback()
            raise

    def update_deployment_status(self, deployment_id: int, status: str) -> Optional[ShaderDeployment]:
        try:
            deployment = self.db.query(ShaderDeployment).filter(
                ShaderDeployment.id == deployment_id
            ).first()
            if deployment:
                deployment.status = status
                if status == "completed":
                    deployment.completed_at = datetime.utcnow()
                self._safe_commit()
                self.db.refresh(deployment)
            return deployment
        except SQLAlchemyError as e:
            logger.error(f"Failed to update deployment status: {e}")
            self.db.rollback()
            raise
