from typing import Dict, Any
from fastapi import BackgroundTasks
from .repository import TasksRepository
import logging

import asyncio

logger = logging.getLogger("app.domains.tasks.service")
class TasksService:
    def __init__(self, db):
        self.repo = TasksRepository(db)

    def start_bio_task(self, background_tasks: BackgroundTasks, user_id: str, access_token: str, bio_service):
        task_id = self.repo.create(user_id=user_id, domain="bio")
        background_tasks.add_task(self._run_bio_task, task_id, user_id, access_token, bio_service)
        return task_id

    def start_all_domains_task(
        self,
        background_tasks: BackgroundTasks,
        user_id: str,
        access_token: str,
        services: Dict[str, Any],
    ):
        task_id = self.repo.create(user_id=user_id, domain="all")
        background_tasks.add_task(
            self._run_all_domains_task, task_id, user_id, access_token, services
        )
        return task_id

    async def _run_all_domains_task(
        self,
        task_id: str,
        user_id: str,
        access_token: str,
        services: Dict[str, Any],
    ):
        try:
            self.repo.update(task_id, status="running")
            logger.info(f"Starting all-domains task {task_id} for user {user_id}")
            
            domain_names = [
                "bio",
                "skills",
                "certifications",
                "educations",
                "occupations",
                "media",
                "email_addresses",
                "phone_numbers",
            ]
            results = await asyncio.gather(
                services["bio"].fetch_and_store(user_id=user_id, access_token=access_token),
                services["skills"].fetch_and_store(user_id=user_id, access_token=access_token),
                services["certifications"].fetch_and_store(user_id=user_id, access_token=access_token),
                services["educations"].fetch_and_store(user_id=user_id, access_token=access_token),
                services["occupations"].fetch_and_store(user_id=user_id, access_token=access_token),
                services["media"].fetch_and_store(user_id=user_id, access_token=access_token),
                services["email_addresses"].fetch_and_store(user_id=user_id, access_token=access_token),
                services["phone_numbers"].fetch_and_store(user_id=user_id, access_token=access_token),
                return_exceptions=True,
            )
            
            # Log results for each domain
            errors = []
            failed_domains = []
            success_domains = []
            
            for domain_name, result in zip(domain_names, results):
                if isinstance(result, Exception):
                    error_detail = {
                        "domain": domain_name,
                        "error_type": type(result).__name__,
                        "error_message": str(result),
                    }
                    logger.error(f"Domain '{domain_name}' failed for user {user_id}: {type(result).__name__}: {result}", exc_info=result)
                    errors.append(error_detail)
                    failed_domains.append(domain_name)
                else:
                    logger.info(f"Domain '{domain_name}' completed successfully for user {user_id}")
                    success_domains.append(domain_name)
            
            if errors:
                logger.error(f"Task {task_id} failed with {len(errors)} error(s) out of {len(domain_names)} domains")
                self.repo.update(
                    task_id, 
                    status="failed", 
                    error=str(errors[0]["error_message"]),
                    failed_domains=failed_domains,
                    success_domains=success_domains,
                    error_details=errors
                )
            else:
                logger.info(f"Task {task_id} completed successfully - all {len(domain_names)} domains fetched")
                self.repo.update(task_id, status="finished", success_domains=success_domains)
        except Exception as e:
            logger.exception(f"Task {task_id} encountered unexpected error: {e}")
            self.repo.update(task_id, status="failed", error=str(e))

    def get(self, task_id: str) -> Dict[str, Any]:
        return self.repo.get(task_id) or {}
