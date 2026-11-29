from typing import Any

from sqlalchemy.orm import selectinload

from models import items_model


def item_load_options() -> tuple[Any, ...]:
    return (
        selectinload(items_model.HuutoItem.shipping),
        selectinload(items_model.HuutoItem.country),
        selectinload(items_model.HuutoItem.subtitle),
        selectinload(items_model.HuutoItem.region),
        selectinload(items_model.HuutoItem.condition),
        selectinload(items_model.HuutoItem.packaging),
        selectinload(items_model.HuutoItem.discount_info),
        selectinload(items_model.HuutoItem.media_format),
        selectinload(items_model.HuutoItem.genre),
        selectinload(items_model.HuutoItem.images),
    )
