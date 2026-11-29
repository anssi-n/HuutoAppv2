from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from common import common_types
from config import settings
from models import task_log_model
from schemas import huutoapp_queue_schema

UTC = ZoneInfo("UTC")


async def create_queue_msg(id: int,
                           task_type: common_types.TaskType,
                           add_keywords: int,
                           details: dict[str, Any],
                           db: AsyncSession,
                           redis: Redis) -> int:
    # Create task log entry
    task_log = task_log_model.TaskLog(
        task = task_type,
        status = common_types.TaskStatus.ongoing,
        details = details)

    db.add(task_log)
    await db.commit()
    await db.refresh(task_log)

    queue_msg = huutoapp_queue_schema.QueueMessage(
        task = huutoapp_queue_schema.Task(
            task = task_type,
            log_id = task_log.id,
            id = id,
            add_keywords = add_keywords
        ),
        created_at = datetime.now(UTC),
        retries = 0

    )
    await redis.lpush(settings.redis_queue_name, queue_msg.model_dump_json()) # type: ignore
    return task_log.id
