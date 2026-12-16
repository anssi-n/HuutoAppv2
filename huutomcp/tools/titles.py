from datetime import datetime
from typing import Annotated, Optional

from fastmcp import FastMCP, Context
from fastmcp.dependencies import Depends
from fastmcp.exceptions import ToolError
from pydantic import Field
from redis.asyncio import Redis
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from logger import logger
from common import common_types
from image_utils import delete_image
from common.queue_utils import create_queue_msg
from db import get_fastmcp_db
from models import items_model
from redis_queue import get_redis
from schemas import items_schema
from huutomcp.deps import (
    HELSINKI,
    UTC,
    Condition,
    MediaFormat,
    Status,
    admin_tool_auth,
    get_doc,
    log_toolcall,
    public_tool_auth,
)
from huutomcp.queries import item_load_options

titles = FastMCP("HuutoApp Titles")


@titles.tool(auth=public_tool_auth,
             description=get_doc("list_titles"))
@log_toolcall
async def list_titles(*,
                      media_format: Annotated[Optional[MediaFormat], Field(  # type: ignore[valid-type]
                          description=get_doc("list_titles", param="media_format")
                      )] = None,
                      condition: Annotated[Optional[Condition], Field(  # type: ignore[valid-type]
                          description=get_doc("list_titles", param="condition")
                      )] = None,
                      status: Annotated[Optional[Status] | None, Field(  # type: ignore[valid-type]
                          description=get_doc("list_titles", param="status")
                      )] = None,
                      db: AsyncSession = Depends(get_fastmcp_db)) -> list[items_schema.ItemResponse]:

    select_stm = select(items_model.HuutoItem).options(*item_load_options())

    if media_format is not None:
        select_stm = select_stm.where(items_model.HuutoItem.media_format.has(value=media_format))
    if condition is not None:
        select_stm = select_stm.where(items_model.HuutoItem.condition.has(value=condition))

    now = datetime.now(HELSINKI).astimezone(UTC)
    if status == "draft":
        select_stm = select_stm.where(or_(
            items_model.HuutoItem.huuto_id.is_(None),
            items_model.HuutoItem.huuto_closing_time.is_(None)))
    elif status == "closed":
        select_stm = select_stm.where(items_model.HuutoItem.huuto_closing_time < now)
    elif status == "open":
        select_stm = select_stm.where(and_(
            items_model.HuutoItem.huuto_id.is_not(None),
            items_model.HuutoItem.huuto_closing_time.is_not(None),
            items_model.HuutoItem.huuto_closing_time >= now))

    result = await db.execute(select_stm)
    items = [items_schema.ItemResponse.model_validate(item) for item in result.scalars().all()]
    return items


@titles.tool(auth=public_tool_auth,
             description=get_doc("search_titles"))
@log_toolcall
async def search_titles(*,
                        search_criteria: Annotated[str,
                                                   Field(
                                                       description=get_doc("search_titles", param="search_criteria"),
                                                       min_length=1,
                                                       max_length=20,
                                                   )],
                        db: AsyncSession = Depends(get_fastmcp_db)) -> list[items_schema.ItemResponse]:

    select_stm = select(items_model.HuutoItem).options(*item_load_options())
    select_stm = select_stm.where(func.concat(items_model.HuutoItem.keywords, items_model.HuutoItem.title, items_model.HuutoItem.description).ilike(f"%{search_criteria}%"))
    result = await db.execute(select_stm)
    items = [items_schema.ItemResponse.model_validate(item) for item in result.scalars().all()]
    return items


@titles.tool(auth=admin_tool_auth,
             description=get_doc("publish_draft_title"))
@log_toolcall
async def publish_draft_title(*,
                              title_id: Annotated[int,
                                                  Field(
                                                      description=get_doc("publish_draft_title", param="title_id")
                                                  )],
                              add_keywords: Annotated[bool,
                                                      Field(
                                                          description=get_doc("publish_draft_title", param="add_keywords")
                                                      )],
                              redis: Redis = Depends(get_redis),  # type: ignore[assignment]
                              db: AsyncSession = Depends(get_fastmcp_db)) -> items_schema.PublishResponse:

    result = await db.execute(select(items_model.HuutoItem).where(items_model.HuutoItem.id == title_id))
    item = result.scalars().first()

    if item is None:
        raise ToolError(f"No title found with title id {title_id}.")

    if item.huuto_id is not None:
        raise ToolError(f"Title with title id {title_id} is not in draft state. It already has huuto_id {item.huuto_id}.")

    task_id = await create_queue_msg(
        item.id,
        common_types.TaskType.AddItem,
        int(add_keywords),
        {"item_id": item.id},
        db,
        redis
    )

    return items_schema.PublishResponse(task_id=task_id, item_id=item.id, title=item.title)


@titles.tool(auth=admin_tool_auth,
             description=get_doc("republish_title"))
@log_toolcall
async def republish_title(*,
                          title_id: Annotated[int,
                                              Field(
                                                  description=get_doc("republish_title", param="title_id")
                                              )],
                          add_keywords: Annotated[bool,
                                                  Field(
                                                      description=get_doc("republish_title", param="add_keywords")
                                                  )],
                          redis: Redis = Depends(get_redis),  # type: ignore[assignment]
                          db: AsyncSession = Depends(get_fastmcp_db)) -> items_schema.PublishResponse:

    result = await db.execute(select(items_model.HuutoItem).where(items_model.HuutoItem.id == title_id))
    item = result.scalars().first()

    if item is None:
        raise ToolError(f"No title found with title id {title_id}.")

    if item.huuto_closing_time is None:
        raise ToolError(f"Title with title id {title_id} is not yet published to Huuto.net. Unable to republish.")

    task_id = await create_queue_msg(
        item.id,
        common_types.TaskType.RelistItem,
        int(add_keywords),
        {"item_id": item.id},
        db,
        redis
    )

    return items_schema.PublishResponse(task_id=task_id, item_id=item.id, title=item.title)

@titles.tool(auth=admin_tool_auth,
             description=get_doc("delete_title"))
@log_toolcall
async def delete_title(*,
                        title_id: Annotated[int,
                                              Field(
                                                  description=get_doc("delete_title", param="title_id")
                                              )],
                        close_huuto_only: Annotated[bool, Field(description=get_doc("delete_title", param="close_huuto_only"))] = False,
                        confirm: Annotated[bool, Field(description="Set true to confirm when interactive elicitation is unavailable")] = False,
                        ctx: Context,
                        redis: Redis = Depends(get_redis),  # type: ignore[assignment]
                        db: AsyncSession = Depends(get_fastmcp_db)) -> items_schema.DeleteResponse | str:

    result = await db.execute(select(items_model.HuutoItem).where(items_model.HuutoItem.id == title_id))
    item = result.scalars().first()

    if item is None:
        raise ToolError(f"No title found with title id {title_id}.")

    if not confirm:
        confirmation_message = (
            f"Are you sure you want to remove listing of {item.title} from Huuto.net?"
            if close_huuto_only else
            f"Are you sure you want to permanently delete title {item.title}?"
        )
        try:
            elicited = await ctx.elicit(message=confirmation_message, response_type=bool)
        except Exception as e:
            logger.warning("delete_title elicitation failed (title_id=%s): %r", title_id, e)
            return "Confirmation required. Interactive prompt unavailable; re-run with confirm=true."
        if elicited.action != "accept" or not elicited.data:
            logger.info(f"Deletion cancelled by user.")
            return "Deletion cancelled by user."
 
    logger.info(f"Deletion approved by user.")

    if not close_huuto_only:
        await db.delete(item)
        await db.commit()

        for image in item.images:
            delete_image(image.filename)
    else:
        item.huuto_closing_time = datetime.now(HELSINKI).astimezone(UTC)
        await db.commit()

    if item.huuto_id:
        task_id = await create_queue_msg(
            item.huuto_id,
            common_types.TaskType.CloseItem,
            0,
            {"huuto_id": item.huuto_id},
            db,
            redis
        )
    else:
        task_id = None

    return items_schema.DeleteResponse(
        title = item.title,
        item_id = item.id,
        task_id = task_id,
        huuto_only = close_huuto_only
    )
