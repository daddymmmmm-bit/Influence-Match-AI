
"""Optional AI campaign brief parsing."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Optional

from matcher import Brief


class ParsedBrief(BaseModel):

    niche: str = ""

    min_followers: Optional[int] = None
    max_followers: Optional[int] = None
    min_views: Optional[int] = None
    max_price: Optional[float] = None

    platforms: list[str] = Field(
        default_factory=list
    )

    barter_only: bool = False
    moscow_only: bool = False
    brand_safe_only: bool = False

    count: int = 20


def parse_with_ai(
    user_text: str,
    api_key: str,
    model: str = "gpt-4.1-mini",
) -> Brief:

    from openai import OpenAI

    client = OpenAI(api_key=api_key)

    response = client.responses.parse(
        model=model,
        input=[
            {
                "role": "system",
                "content": (
                    "Extract explicit influencer campaign "
                    "filters from the user's text. "
                    "Do not invent prices, metrics, cities, "
                    "platforms, safety approvals or defaults. "
                    "Do not use external influencer data. "
                    "Convert follower and view quantities "
                    "to numbers. "
                    "Only set moscow_only if Moscow is "
                    "explicitly mandatory. "
                    "Only set brand_safe_only when brand "
                    "safety is explicitly required. "
                    "Only set barter_only when barter "
                    "is requested. "
                    "Platforms may only be Instagram, "
                    "Telegram, TikTok, VK, YouTube, "
                    "Reddit, Other. "
                    "If count is absent use 20. "
                    "Return the niche as a concise subject "
                    "phrase in the user's language."
                ),
            },
            {
                "role": "user",
                "content": user_text,
            },
        ],
        text_format=ParsedBrief,
    )

    p = response.output_parsed

    if p is None:
        raise ValueError(
            "AI did not provide a structured brief"
        )

    b = Brief(
        niche=p.niche,
        min_followers=p.min_followers,
        max_followers=p.max_followers,
        min_views=p.min_views,
        max_price=p.max_price,
        platforms=tuple(p.platforms),
        barter_only=p.barter_only,
        moscow_only=p.moscow_only,
        brand_safe_only=p.brand_safe_only,
        count=p.count,
    )

    b.validate()

    return b
