from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import UploadedDocument
from app.models.user import User
from app.repositories.analytics_repo import AnalyticsRepository
from app.repositories.application_repo import ApplicationRepository
from app.schemas.document import DocumentResponse
from app.services.application_service import ApplicationService
from app.services.workflow_service import WorkflowService
from app.utils.file_validation import validate_upload_file
from app.utils.workflow_rules import DOCUMENT_LABELS


class DocumentService:
    """Handles safe document validation, private storage, listing, and authorized retrieval."""

    def __init__(self) -> None:
        self.app_repo = ApplicationRepository()
        self.app_service = ApplicationService()
        self.analytics_repo = AnalyticsRepository()
        self.workflow = WorkflowService()

    async def upload_document(
        self,
        db: Session,
        user: User,
        application_id: int,
        document_type: str,
        file: UploadFile,
    ) -> DocumentResponse:
        app = self.app_service.ensure_access(self.app_repo.get_by_id(db, application_id), user)
        if document_type not in DOCUMENT_LABELS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported document_type '{document_type}'.",
            )

        self.analytics_repo.log_event(
            db=db,
            application_id=app.id,
            event_type="document_upload_started",
            step_key="documents",
            metadata={"document_type": document_type},
        )

        settings = get_settings()
        content = await file.read()

        try:
            safe_name, detected_mime, storage_key = validate_upload_file(
                filename=file.filename,
                declared_mime=file.content_type,
                content=content,
                max_size_bytes=settings.max_upload_size_bytes,
            )
        except HTTPException as exc:
            self.analytics_repo.log_event(
                db=db,
                application_id=app.id,
                event_type="document_upload_failed",
                step_key="documents",
                metadata={"document_type": document_type, "reason": str(exc.detail)},
            )
            raise

        target_path = settings.resolved_storage_dir / storage_key
        target_path.write_bytes(content)

        doc = self.app_repo.add_document(
            db=db,
            application_id=app.id,
            document_type=document_type,
            original_filename=safe_name,
            storage_key=storage_key,
            mime_type=detected_mime,
            size_bytes=len(content),
        )

        refreshed = self.app_repo.get_by_id(db, app.id)
        if refreshed is not None:
            docs_step = self.app_repo.get_step(db, app.id, "documents")
            if docs_step is not None and not self.workflow.get_missing_documents(refreshed):
                docs_step.status = "completed"
                docs_step.completed_at = datetime.now(timezone.utc)
                docs_step.data_json = {"uploaded_count": len(refreshed.documents)}
            refreshed.current_stage = self.workflow.determine_next_stage(refreshed)
            db.commit()

        self.analytics_repo.log_event(
            db=db,
            application_id=app.id,
            event_type="document_upload_succeeded",
            step_key="documents",
            metadata={"document_type": document_type, "mime_type": detected_mime},
        )
        return DocumentResponse.model_validate(doc)

    def list_documents(self, db: Session, user: User, application_id: int) -> list[DocumentResponse]:
        app = self.app_service.ensure_access(self.app_repo.get_by_id(db, application_id), user)
        return [DocumentResponse.model_validate(d) for d in app.documents]

    def get_document_file(
        self, db: Session, user: User, document_id: int
    ) -> tuple[UploadedDocument, Path]:
        doc = self.app_repo.get_document_by_id(db, document_id)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            )
        self.app_service.ensure_access(doc.application, user)

        settings = get_settings()
        file_path = settings.resolved_storage_dir / Path(doc.storage_key).name
        if not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored document file could not be located.",
            )
        return doc, file_path
