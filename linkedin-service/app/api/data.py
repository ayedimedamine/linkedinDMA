from fastapi import APIRouter, Depends, BackgroundTasks, WebSocket, WebSocketDisconnect
from ..dependencies import get_mongo_db
from ..domains.bio.repository import BioRepository
from ..domains.bio.service import BioService
from ..domains.skills.repository import SkillsRepository
from ..domains.skills.service import SkillsService
from ..domains.certifications.repository import CertificationsRepository
from ..domains.certifications.service import CertificationsService
from ..domains.educations.repository import EducationsRepository
from ..domains.educations.service import EducationsService
from ..domains.occupations.repository import OccupationsRepository
from ..domains.occupations.service import OccupationsService
from ..domains.media.repository import MediaRepository
from ..domains.media.service import MediaService
from ..domains.tasks.service import TasksService
from app.core.security import get_access_token
from app.core.exceptions import (
    ExternalServiceError,
    BioNotFoundError,
    SkillsNotFoundError,
    CertificationsNotFoundError,
    OccupationsNotFoundError,
    EducationsNotFoundError,
    MediaNotFoundError,
    TaskNotFoundError,
)
from .models import AllDataResponse
import logging
import asyncio
import json
from datetime import datetime
logger = logging.getLogger("app.api.data")

router = APIRouter()


@router.post("/bio")
async def collect_bio(user_id: str, access_token: str = Depends(get_access_token), db=Depends(get_mongo_db)):
    """Collect LinkedIn BIO snapshot data using domain service and repository.

    The request must include `user_id`. The access token is fetched from Mongo
    for that user via the `get_access_token` dependency. If no valid token is
    present the dependency will raise HTTP 401 with the appropriate message.
    """
    
    repo = BioRepository(db)
    service = BioService(repo)
    try:
        res = await service.fetch_and_store(user_id=user_id, access_token=access_token)
    except Exception as exc:
        logger.exception("Failed to fetch LinkedIn bio via domain service")
        raise ExternalServiceError(f"Failed to fetch bio: {str(exc)}")

    return {"user_id": user_id, "status": "bio_collected", "data" : res} 




@router.get("/bio")
async def get_bio(user_id: str, db=Depends(get_mongo_db)):
    repo = BioRepository(db)
    doc = repo.get(user_id)
    if not doc:
        raise BioNotFoundError(f"Bio not found for user {user_id}")
    return {"user_id": user_id, "data": doc}


@router.post("/skills")
async def collect_skills(user_id: str, access_token: str = Depends(get_access_token), db=Depends(get_mongo_db)):
    """Collect LinkedIn SKILLS snapshot data and store by user."""

    repo = SkillsRepository(db)
    service = SkillsService(repo)
    try:
        res = await service.fetch_and_store(user_id=user_id, access_token=access_token)
    except Exception as exc:
        logger.exception("Failed to fetch LinkedIn skills via domain service")
        raise ExternalServiceError(f"Failed to fetch skills: {str(exc)}")

    return {"user_id": user_id, "status": "skills_collected", "data": res}


@router.get("/skills")
async def get_skills(user_id: str, db=Depends(get_mongo_db)):
    repo = SkillsRepository(db)
    doc = repo.get(user_id)
    if not doc:
        raise SkillsNotFoundError(f"Skills not found for user {user_id}")
    return {"user_id": user_id, "data": doc}


@router.post("/certifications")
async def collect_certifications(user_id: str, access_token: str = Depends(get_access_token), db=Depends(get_mongo_db)):
    """Collect LinkedIn CERTIFICATIONS snapshot data and store by user."""

    repo = CertificationsRepository(db)
    service = CertificationsService(repo)
    try:
        res = await service.fetch_and_store(user_id=user_id, access_token=access_token)
    except Exception as exc:
        logger.exception("Failed to fetch LinkedIn certifications via domain service")
        raise ExternalServiceError(f"Failed to fetch certifications: {str(exc)}")

    return {"user_id": user_id, "status": "certifications_collected", "data": res}


@router.get("/certifications")
async def get_certifications(user_id: str, db=Depends(get_mongo_db)):
    repo = CertificationsRepository(db)
    doc = repo.get(user_id)
    if not doc:
        raise CertificationsNotFoundError(f"Certifications not found for user {user_id}")
    return {"user_id": user_id, "data": doc}


@router.post("/occupations")
async def collect_occupations(user_id: str, access_token: str = Depends(get_access_token), db=Depends(get_mongo_db)):
    """Collect LinkedIn POSITIONS snapshot data and store by user."""

    repo = OccupationsRepository(db)
    service = OccupationsService(repo)
    try:
        res = await service.fetch_and_store(user_id=user_id, access_token=access_token)
    except Exception as exc:
        logger.exception("Failed to fetch LinkedIn occupations via domain service")
        raise ExternalServiceError(f"Failed to fetch occupations: {str(exc)}")

    return {"user_id": user_id, "status": "occupations_collected", "data": res}


@router.get("/occupations")
async def get_occupations(user_id: str, db=Depends(get_mongo_db)):
    repo = OccupationsRepository(db)
    doc = repo.get(user_id)
    if not doc:
        raise OccupationsNotFoundError(f"Occupations not found for user {user_id}")
    return {"user_id": user_id, "data": doc}


@router.post("/educations")
async def collect_educations(user_id: str, access_token: str = Depends(get_access_token), db=Depends(get_mongo_db)):
    """Collect LinkedIn EDUCATION snapshot data and store by user."""

    repo = EducationsRepository(db)
    service = EducationsService(repo)
    try:
        res = await service.fetch_and_store(user_id=user_id, access_token=access_token)
    except Exception as exc:
        logger.exception("Failed to fetch LinkedIn educations via domain service")
        raise ExternalServiceError(f"Failed to fetch educations: {str(exc)}")

    return {"user_id": user_id, "status": "educations_collected", "data": res}


@router.get("/educations")
async def get_educations(user_id: str, db=Depends(get_mongo_db)):
    repo = EducationsRepository(db)
    doc = repo.get(user_id)
    if not doc:
        raise EducationsNotFoundError(f"Educations not found for user {user_id}")
    return {"user_id": user_id, "data": doc}


@router.post("/tasks/collect")
def start_all_domains_task(
    user_id: str,
    background_tasks: BackgroundTasks,
    access_token: str = Depends(get_access_token),
    db=Depends(get_mongo_db),
):
    tasks_service = TasksService(db)
    services = {
        "bio": BioService(BioRepository(db)),
        "skills": SkillsService(SkillsRepository(db)),
        "certifications": CertificationsService(CertificationsRepository(db)),
        "educations": EducationsService(EducationsRepository(db)),
        "occupations": OccupationsService(OccupationsRepository(db)),
        "media": MediaService(MediaRepository(db)),
    }
    task_id = tasks_service.start_all_domains_task(
        background_tasks,
        user_id=user_id,
        access_token=access_token,
        services=services,
    )
    return {"task_id": task_id, "status": "queued"}


@router.get("/tasks/{task_id}")
def get_task_status(task_id: str, db=Depends(get_mongo_db)):
    tasks_service = TasksService(db)
    task = tasks_service.get(task_id)
    if not task:
        raise TaskNotFoundError(f"Task {task_id} not found")
    # Normalize ObjectId to string for _id
    if task.get("_id") is not None:
        task["_id"] = str(task["_id"])
    return task


@router.post("/media")
async def collect_media(user_id: str, access_token: str = Depends(get_access_token), db=Depends(get_mongo_db)):
    """Collect LinkedIn RICH_MEDIA snapshot data and store by user."""

    repo = MediaRepository(db)
    service = MediaService(repo)
    try:
        res = await service.fetch_and_store(user_id=user_id, access_token=access_token)
    except Exception as exc:
        logger.exception("Failed to fetch LinkedIn media via domain service")
        raise ExternalServiceError(f"Failed to fetch media: {str(exc)}")

    return {"user_id": user_id, "status": "media_collected", "data": res}


@router.get("/media")
async def get_media(user_id: str, db=Depends(get_mongo_db)):
    repo = MediaRepository(db)
    doc = repo.get(user_id)
    if not doc:
        raise MediaNotFoundError(f"Media not found for user {user_id}")
    return {"user_id": user_id, "data": doc}


@router.get("/all")
async def get_all_data(user_id: str, db=Depends(get_mongo_db)):
    """Retrieve all domain data for a user in a unified, validated response."""
    
    bio_repo = BioRepository(db)
    skills_repo = SkillsRepository(db)
    certifications_repo = CertificationsRepository(db)
    educations_repo = EducationsRepository(db)
    occupations_repo = OccupationsRepository(db)
    media_repo = MediaRepository(db)
    
    # Fetch all domain data
    bio_data = bio_repo.get(user_id)
    skills_data = skills_repo.get(user_id)
    certifications_data = certifications_repo.get(user_id)
    educations_data = educations_repo.get(user_id)
    occupations_data = occupations_repo.get(user_id)
    media_data = media_repo.get(user_id)
    
    # Create validated response
    response = AllDataResponse(
        user_id=user_id,
        bio=bio_data,
        skills=skills_data,
        certifications=certifications_data,
        educations=educations_data,
        occupations=occupations_data,
        media=media_data,
    )
    
    return response


@router.websocket("/ws/fetch/{user_id}")
async def websocket_fetch_all(websocket: WebSocket, user_id: str, db=Depends(get_mongo_db)):
    """
    WebSocket endpoint that fetches all LinkedIn domains in parallel 
    and streams real-time status updates back to the client.
    
    Server sends: 
      - {"domain": "bio", "status": "started", "timestamp": "..."}
      - {"domain": "bio", "status": "completed", "data": {...}, "timestamp": "..."}
      - {"domain": "bio", "status": "failed", "error": "...", "timestamp": "..."}
      - {"status": "all_completed", "summary": {...}, "timestamp": "..."}
    """
    await websocket.accept()
    access_token = get_access_token(user_id=user_id, db=db)
    try:
        
        # Initialize all services
        services = {
            "bio": BioService(BioRepository(db)),
            "skills": SkillsService(SkillsRepository(db)),
            "certifications": CertificationsService(CertificationsRepository(db)),
            "educations": EducationsService(EducationsRepository(db)),
            "occupations": OccupationsService(OccupationsRepository(db)),
            "media": MediaService(MediaRepository(db)),
        }
        
        # Track results
        results = {}
        errors = {}
        
        async def fetch_domain(domain_name: str, service):
            """Fetch a single domain and send status updates via WebSocket"""
            try:
                # Send started status
                await websocket.send_json({
                    "domain": domain_name,
                    "status": "started",
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # Fetch and store data
                result = await service.fetch_and_store(
                    user_id=user_id,
                    access_token=access_token
                )
                
                # Store result
                results[domain_name] = result
                
                # Send completed status with data
                await websocket.send_json({
                    "domain": domain_name,
                    "status": "completed",
                    "data": result,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                logger.info(f"Domain {domain_name} fetched successfully for user {user_id}")
                
            except Exception as exc:
                # Store error
                error_msg = str(exc)
                errors[domain_name] = error_msg
                
                # Send failed status with error
                await websocket.send_json({
                    "domain": domain_name,
                    "status": "failed",
                    "error": error_msg,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                logger.exception(f"Failed to fetch {domain_name} for user {user_id}")
        
        # Launch all domain fetches in parallel
        await websocket.send_json({
            "status": "all_started",
            "domains": list(services.keys()),
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Execute all fetches concurrently
        await asyncio.gather(
            *[fetch_domain(domain, service) for domain, service in services.items()],
            return_exceptions=True
        )
        
        # Send final summary
        await websocket.send_json({
            "status": "all_completed",
            "summary": {
                "total_domains": len(services),
                "successful": len(results),
                "failed": len(errors),
                "results": results,
                "errors": errors
            },
            "timestamp": datetime.utcnow().isoformat()
        })
        
        logger.info(f"All domains processed for user {user_id}. Success: {len(results)}, Failed: {len(errors)}")
        
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for user {user_id}")
    except json.JSONDecodeError:
        await websocket.send_json({
            "status": "error",
            "error": "Invalid JSON format",
            "timestamp": datetime.utcnow().isoformat()
        })
        await websocket.close()
    except Exception as exc:
        logger.exception(f"WebSocket error for user {user_id}")
        try:
            await websocket.send_json({
                "status": "error",
                "error": str(exc),
                "timestamp": datetime.utcnow().isoformat()
            })
        except:
            pass
        await websocket.close()
