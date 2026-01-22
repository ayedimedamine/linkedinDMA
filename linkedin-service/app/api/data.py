from fastapi import APIRouter, Query
from ..domains.bio.service import BioService
from ..domains.skills.service import SkillsService
from ..domains.certifications.service import CertificationsService
from ..domains.educations.service import EducationsService
from ..domains.occupations.service import OccupationsService
from ..domains.media.service import MediaService
from ..domains.email_addresses.service import EmailAddressesService
from ..domains.phone_numbers.service import PhoneNumbersService
from app.core.exceptions import (
    ExternalServiceError,
)
import logging
import asyncio
from datetime import datetime

logger = logging.getLogger("app.api.data")

router = APIRouter()


@router.post("/collect")
async def collect_all_domains(
    user_id: str,
    access_token: str = Query(..., description="LinkedIn access token"),
):
    """Fetch all domains (bio, skills, certifications, educations, occupations, media) 
    in parallel and return results directly. No data is stored (fully stateless).
    
    Args:
        user_id: LinkedIn user ID
        access_token: Valid LinkedIn OAuth access token
        
    Returns:
        Dictionary with collected data and errors for each domain
    """
    
    services = {
        "bio": BioService(),
        "skills": SkillsService(),
        "certifications": CertificationsService(),
        "educations": EducationsService(),
        "occupations": OccupationsService(),
        "media": MediaService(),
        "email_addresses": EmailAddressesService(),
        "phone_numbers": PhoneNumbersService(),
    }
    
    results = {}
    errors = {}
    
    async def fetch_domain(domain_name: str, service):
        """Fetch a single domain"""
        try:
            result = await service.fetch_and_store(
                user_id=user_id,
                access_token=access_token
            )
            results[domain_name] = result
            logger.info(f"Domain {domain_name} fetched successfully for user {user_id}")
        except Exception as exc:
            error_msg = str(exc)
            errors[domain_name] = error_msg
            logger.exception(f"Failed to fetch {domain_name} for user {user_id}")
    
    # Execute all fetches concurrently
    await asyncio.gather(
        *[fetch_domain(domain, service) for domain, service in services.items()],
        return_exceptions=True
    )
    
    return {
        "user_id": user_id,
        "timestamp": datetime.utcnow().isoformat(),
        "data": results,
        "errors": errors,
        "summary": {
            "total_domains": len(services),
            "successful": len(results),
            "failed": len(errors)
        }
    }





