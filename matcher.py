
"""InfluenceMatch AI — deterministic influencer matching."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import csv
import io
import re
import sqlite3
import unicodedata
from urllib.parse import urlsplit, urlunsplit


DATA_DIR = Path(__file__).parent / "data"

DB_PATH = DATA_DIR / "influencers.sqlite"

HISTORY_PATH = (
    DATA_DIR / "business_academy_historical_selection.csv"
)


TOPIC_GROUPS = {
    "business": [
        "бизнес", "предприним", "business",
        "бухгалтер", "финанс", "маркет",
        "marketing", "продаж", "sales",
        "менедж", "career", "карьер",
        "hr", "recruit", "рекрут",
        "аналит", "инвест", "management",
        "управлен", "ai", "нейрос",
        "обуч", "образован", "education",
    ],
    "fitness": [
        "спорт", "фитнес", "fitness",
        "sport", "workout", "тренир",
        "nutrition", "питани", "зож",
        "wellness", "здоров", "еда",
        "food", "рецепт", "recipe",
    ],
    "beauty": [
        "beauty", "бьюти", "космет",
        "макияж", "skincare",
        "уход", "красот", "makeup",
    ],
    "fashion": [
        "fashion", "мода", "стиль",
        "style", "одежд", "гардероб", "look",
    ],
    "travel": [
        "travel", "путешеств", "туризм",
        "отел", "маршрут",
    ],
    "lifestyle": [
        "lifestyle", "лайфстайл",
        "жизнь", "блог", "семья", "family",
    ],
    "tech": [
        "технолог", "нейрос", "digital",
        "it", "software", "ai",
        "tech", "разработ", "программ",
    ],
}


def clean_text(s: object) -> str:
    return (
        unicodedata.normalize("NFKC", str(s or ""))
        .casefold()
        .replace("ё", "е")
    )


def clean_url(url: str) -> str:

    if not url:
        return ""

    parts = urlsplit(url)

    if parts.scheme not in ("http", "https"):
        return url

    return urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        "",
        "",
    ))


@dataclass(frozen=True)
class Brief:

    niche: str = ""
    min_followers: int | None = None
    max_followers: int | None = None
    min_views: int | None = None
    max_price: float | None = None
    platforms: tuple[str, ...] = ()
    barter_only: bool = False
    moscow_only: bool = False
    brand_safe_only: bool = False
    count: int = 20

    def validate(self) -> None:

        if not 1 <= self.count <= 100:
            raise ValueError(
                "Number of candidates must be between 1 and 100."
            )

        if (
            self.min_followers is not None
            and self.min_followers < 0
        ):
            raise ValueError(
                "Minimum followers cannot be negative."
            )

        if (
            self.max_followers is not None
            and self.max_followers < 0
        ):
            raise ValueError(
                "Maximum followers cannot be negative."
            )

        if (
            self.min_followers is not None
            and self.max_followers is not None
            and self.min_followers > self.max_followers
        ):
            raise ValueError(
                "Minimum followers exceeds maximum followers."
            )

        if (
            self.min_views is not None
            and self.min_views < 0
        ):
            raise ValueError(
                "Minimum views cannot be negative."
            )

        if (
            self.max_price is not None
            and self.max_price < 0
        ):
            raise ValueError(
                "Maximum price cannot be negative."
            )


def load_profiles(path: Path = DB_PATH) -> list[dict]:

    if not path.exists():
        raise FileNotFoundError(
            f"Database missing: {path}"
        )

    con = sqlite3.connect(
        f"file:{path.as_posix()}?mode=ro",
        uri=True,
    )

    con.row_factory = sqlite3.Row

    try:

        profiles = [
            dict(x)
            for x in con.execute(
                "SELECT * FROM profiles"
            )
        ]

        flag_map = {}

        for account_key, flag, reason in con.execute(
            "SELECT account_key,flag,reason FROM flags"
        ):
            flag_map.setdefault(
                account_key, []
            ).append((flag, reason))

        for p in profiles:

            p["flags"] = flag_map.get(
                p["account_key"], []
            )

            p["profile_url"] = clean_url(
                p.get("profile_url") or ""
            )

        return profiles

    finally:
        con.close()


def load_historical_barter_status(
    path: Path = HISTORY_PATH,
) -> dict:

    statuses = {}

    if not path.exists():
        return statuses

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as f:

        for row in csv.DictReader(f):

            key = clean_text(
                row.get("Account", "")
            )

            if key:
                statuses[key] = {
                    "status": row.get(
                        "Historical barter status", ""
                    ),
                    "niche": row.get("Niche", ""),
                    "selection_rationale": row.get(
                        "Selection rationale", ""
                    ),
                    "additional_view_metric": row.get(
                        "Additional metric", ""
                    ),
                    "additional_views": row.get(
                        "Additional views", ""
                    ),
                }

    return statuses


def topic_score(
    text: str,
    niche: str,
) -> tuple[float, str]:

    q = clean_text(niche)

    if not q:
        return 0.0, "No topic specified"

    topic = clean_text(text)

    if not topic:
        return -10.0, "Topic not recorded"

    if q in topic:
        return 48.0, "Exact niche match in source"

    groups = [
        name
        for name, tokens in TOPIC_GROUPS.items()
        if (
            name in q
            or any(
                token in q
                for token in tokens
                if len(token) >= 3
            )
        )
    ]

    if not groups:

        query_words = [
            w
            for w in re.findall(r"[\w]+", q)
            if len(w) >= 3
        ]

        shared = [
            w for w in query_words
            if w in topic
        ]

        if shared:
            return 30.0, "Keyword match"

        return -14.0, "Niche not confirmed in source"

    best = 0

    for group in groups:

        hits = sum(
            1
            for token in TOPIC_GROUPS[group]
            if len(token) >= 3 and token in topic
        )

        best = max(best, hits)

    if best:

        return (
            min(45.0, 27.0 + best * 4.0),
            "Related niche from source",
        )

    return -14.0, "Niche not confirmed in source"


def is_history_barter_positive(
    status: str,
) -> bool:

    return clean_text(status) in {
        "agreed",
        "consent",
        "согласовано",
        "согласие",
    }


def search(
    brief: Brief,
    profiles: list[dict],
    barter_statuses: dict | None = None,
) -> tuple[list[dict], dict]:

    brief.validate()

    barter_statuses = barter_statuses or {}

    outcome = {
        "total": len(profiles),
        "excluded": 0,
        "missing_followers": 0,
        "followers_fail": 0,
        "missing_views": 0,
        "views_fail": 0,
        "platform_fail": 0,
        "price_unknown": 0,
        "price_fail": 0,
        "strict_verification_blocked": 0,
        "barter_unknown": 0,
        "eligible": 0,
        "capped": False,
    }

    matches = []

    platforms = {
        clean_text(x)
        for x in brief.platforms
    }

    for p in profiles:

        if (
            p.get("selection_status")
            != "ELIGIBLE_TO_SCREEN"
        ):
            outcome["excluded"] += 1
            continue

        if (
            platforms
            and clean_text(p.get("platform"))
            not in platforms
        ):
            outcome["platform_fail"] += 1
            continue

        followers = p.get("followers")

        if (
            brief.min_followers is not None
            or brief.max_followers is not None
        ):

            if followers is None:
                outcome["missing_followers"] += 1
                continue

            if (
                brief.min_followers is not None
                and followers < brief.min_followers
            ) or (
                brief.max_followers is not None
                and followers > brief.max_followers
            ):
                outcome["followers_fail"] += 1
                continue

        views = p.get("average_views")

        if brief.min_views is not None:

            if views is None:
                outcome["missing_views"] += 1
                continue

            if views < brief.min_views:
                outcome["views_fail"] += 1
                continue

        price = p.get("price_amount")

        if brief.max_price is not None:

            if price is None:
                outcome["price_unknown"] += 1
                continue

            if price > brief.max_price:
                outcome["price_fail"] += 1
                continue

        # Missing verified location / safety data.
        if brief.moscow_only or brief.brand_safe_only:

            outcome["strict_verification_blocked"] += 1
            continue

        history = barter_statuses.get(
            clean_text(p["account_key"]), {}
        )

        historical_status = history.get(
            "status", ""
        )

        mba_origin = (
            "мба" in clean_text(
                p.get("first_source", "")
            )
        )

        if brief.barter_only and not (
            mba_origin
            or is_history_barter_positive(
                historical_status
            )
        ):
            outcome["barter_unknown"] += 1
            continue

        sc, topic_why = topic_score(
            (
                (p.get("topics") or "")
                + " "
                + history.get("niche", "")
            ),
            brief.niche,
        )

        view_signal = (
            0
            if views is None
            else min(
                22.0,
                5 + (views / 10000.0) * 5,
            )
        )

        followers_signal = (
            0
            if followers is None
            else min(
                7.0,
                followers / 4000.0,
            )
        )

        barter_signal = (
            12.0
            if is_history_barter_positive(
                historical_status
            )
            else 6.0 if mba_origin else 0.0
        )

        er = p.get("engagement_rate")

        er_signal = (
            min(7.0, max(0.0, float(er)))
            if er is not None
            else 0
        )

        score = round(
            sc
            + view_signal
            + followers_signal
            + barter_signal
            + er_signal,
            2,
        )

        rationale = [topic_why]

        if brief.barter_only:

            rationale.append(
                "Historical barter consent"
                if is_history_barter_positive(
                    historical_status
                )
                else (
                    "MBA barter database; "
                    "consent not confirmed"
                )
            )

        if views is None:
            rationale.append(
                "Average views unavailable"
            )

        if er is None:
            rationale.append("ER unavailable")

        out = dict(p)

        out.update(
            score=score,
            rationale="; ".join(rationale),
            historical_barter_status=(
                historical_status or "Not recorded"
            ),
        )

        matches.append(out)

    outcome["eligible"] = len(matches)

    matches.sort(
        key=lambda r: (
            r["score"],
            r.get("average_views") or -1,
            r.get("followers") or -1,
        ),
        reverse=True,
    )

    outcome["capped"] = (
        len(matches) > brief.count
    )

    return matches[:brief.count], outcome


def to_csv(rows: list[dict]) -> bytes:

    keys = [
        "display_name",
        "profile_url",
        "platform",
        "topics",
        "followers",
        "average_views",
        "predicted_views",
        "actual_post_views",
        "engagement_rate",
        "price_amount",
        "price_currency",
        "historical_barter_status",
        "score",
        "rationale",
        "first_source",
    ]

    out = io.StringIO()

    writer = csv.DictWriter(
        out,
        fieldnames=keys,
        extrasaction="ignore",
    )

    writer.writeheader()
    writer.writerows(rows)

    return out.getvalue().encode("utf-8-sig")
