
"""InfluenceMatch AI — real-data influencer shortlisting."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import streamlit as st

from matcher import (
    Brief,
    load_profiles,
    load_historical_barter_status,
    search,
    to_csv,
)
from ai_brief import parse_with_ai


st.set_page_config(
    page_title="InfluenceMatch AI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
.block-container {
    padding-top: 2rem;
    max-width: 1310px;
}
[data-testid="stMetric"] {
    border: 1px solid #E7DFF1;
    background: #FFFFFF;
    padding: 14px 18px;
    border-radius: 16px;
}
.hero {
    background: #EAE5FB;
    border: 1px solid #DDD3F5;
    padding: 24px 28px;
    border-radius: 22px;
    margin-bottom: 20px;
}
.hero h1 {
    font-size: 2.55rem;
    font-weight: 840;
    letter-spacing: -.05em;
    color: #352B7D;
    margin: .1em 0;
}
.hero p {
    color: #625C78;
    font-size: 1.04rem;
    max-width: 790px;
}
.eyebrow {
    color: #7664C9;
    letter-spacing: .13em;
    font-weight: 800;
    font-size: .77rem;
}
.safety {
    background: #E5F8EE;
    border: 1px solid #BCE4D0;
    border-radius: 13px;
    padding: 12px 17px;
    color: #245B46;
}
</style>
""",
    unsafe_allow_html=True,
)


def secret_value(key: str, default: str = "") -> str:
    try:
        val = st.secrets.get(key, default)
    except (FileNotFoundError, KeyError):
        val = default
    return str(os.getenv(key, val) or "")


# Password protection
password = secret_value("APP_PASSWORD")

if password:
    if not st.session_state.get("authenticated", False):
        st.title("InfluenceMatch AI · Private access")

        pwd = st.text_input(
            "Access password",
            type="password",
        )

        if st.button("Sign in", type="primary"):
            if pwd == password:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Incorrect password")

        st.stop()
else:
    if os.getenv("ALLOW_LOCAL_NO_PASSWORD") == "1":
        st.warning(
            "Local developer mode without a password."
        )
    else:
        st.error(
            "Set APP_PASSWORD in Streamlit secrets."
        )
        st.stop()


@st.cache_data(show_spinner="Loading influencer database...")
def get_data():
    return (
        load_profiles(),
        load_historical_barter_status(),
    )


try:
    PROFILES, BARTER = get_data()
except Exception as exc:
    st.error(f"Cannot open database: {exc}")
    st.stop()


st.markdown(
    """
<div class="hero">
  <div class="eyebrow">
    INFLUENCEMATCH AI · REAL DATABASE
  </div>
  <h1>Better shortlists, less manual sorting.</h1>
  <p>
    Search influencer records, filter by campaign
    requirements, compare available metrics, and
    make the final selection yourself.
  </p>
</div>
""",
    unsafe_allow_html=True,
)


page = st.sidebar.radio(
    "Workspace",
    [
        "Find influencers",
        "Browse database",
        "Past test results",
        "Data quality & safety",
    ],
)

st.sidebar.caption(
    "Figures are historical and not live verified."
)


if page == "Find influencers":

    st.subheader("New campaign brief")

    api_key = secret_value("OPENAI_API_KEY")

    with st.container(border=True):

        natural = st.text_area(
            "Describe your campaign",
            placeholder=(
                "Find 10 creators for an online business "
                "academy, barter, 1,000–10,000 followers..."
            ),
            height=90,
        )

        parse_clicked = st.button(
            "Parse brief with AI",
            disabled=not api_key,
        )

        st.caption(
            "AI extracts campaign filters. "
            "Actual influencer selection uses your database."
        )

        if parse_clicked:

            if not natural.strip():
                st.warning("Enter a campaign brief.")
            else:
                try:
                    parsed = parse_with_ai(
                        natural,
                        api_key,
                        model=secret_value(
                            "OPENAI_MODEL",
                            "gpt-4.1-mini",
                        ),
                    )

                    st.session_state["brief_values"] = parsed

                    st.success(
                        "Brief parsed. Review the filters."
                    )

                except Exception as exc:
                    st.error(str(exc))

    default = st.session_state.get(
        "brief_values",
        Brief(),
    )

    with st.form("filters"):

        left, middle, right = st.columns([2, 1, 1])

        with left:

            niche = st.text_input(
                "Topic / niche",
                value=default.niche,
                placeholder="business, fitness, beauty...",
            )

            platforms = st.multiselect(
                "Platforms",
                [
                    "Telegram",
                    "VK",
                    "YouTube",
                    "TikTok",
                    "Instagram",
                    "Reddit",
                    "Other",
                ],
                default=list(default.platforms),
            )

        with middle:

            min_followers = st.number_input(
                "Minimum followers",
                min_value=0,
                step=500,
                value=default.min_followers or 0,
            )

            max_followers = st.number_input(
                "Maximum followers",
                min_value=0,
                step=1000,
                value=default.max_followers or 0,
            )

        with right:

            min_views = st.number_input(
                "Minimum average views",
                min_value=0,
                step=1000,
                value=default.min_views or 0,
            )

            max_price = st.number_input(
                "Maximum placement price",
                min_value=0,
                step=1000,
                value=int(default.max_price or 0),
            )

        a, b, c, d = st.columns(4)

        with a:
            barter_only = st.checkbox(
                "Barter / MBA source only",
                value=default.barter_only,
            )

        with b:
            moscow_only = st.checkbox(
                "Moscow verified",
                value=default.moscow_only,
            )

        with c:
            safe_only = st.checkbox(
                "Brand safety verified",
                value=default.brand_safe_only,
            )

        with d:
            count = st.number_input(
                "Number of candidates",
                min_value=1,
                max_value=100,
                value=default.count,
            )

        submitted = st.form_submit_button(
            "Find matching influencers",
            type="primary",
            use_container_width=True,
        )

    if submitted:

        brief = Brief(
            niche=niche,
            min_followers=min_followers or None,
            max_followers=max_followers or None,
            min_views=min_views or None,
            max_price=max_price or None,
            platforms=tuple(platforms),
            barter_only=barter_only,
            moscow_only=moscow_only,
            brand_safe_only=safe_only,
            count=int(count),
        )

        try:
            rows, summary = search(
                brief,
                PROFILES,
                BARTER,
            )

            st.session_state["results"] = rows
            st.session_state["search_summary"] = summary
            st.session_state["last_brief"] = brief
            st.session_state["review"] = {}

        except ValueError as exc:
            st.error(str(exc))

    if "results" in st.session_state:

        rows = st.session_state["results"]
        counts = st.session_state["search_summary"]

        st.divider()
        st.subheader("Ranked shortlist")

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Database matches",
            f"{counts['eligible']:,}",
        )

        c2.metric(
            "Selected",
            len(rows),
        )

        c3.metric(
            "Missing average views",
            f"{counts['missing_views']:,}",
        )

        if st.session_state["last_brief"].barter_only:
            st.info(
                "Barter status is historical. "
                "Confirm a new agreement with each creator."
            )

        if (
            st.session_state["last_brief"].moscow_only
            or st.session_state["last_brief"].brand_safe_only
        ):
            st.warning(
                "Verified location or brand safety "
                "data are not available."
            )

        if not rows:

            st.warning(
                "No profiles meet every mandatory requirement. "
                "Try changing the filters or adding verified data."
            )

        else:

            visible = []

            for i, p in enumerate(rows, start=1):

                visible.append({
                    "Rank": i,
                    "Influencer": (
                        p.get("display_name")
                        or p["account_key"]
                    ),
                    "Profile URL": p["profile_url"],
                    "Platform": p.get("platform"),
                    "Niche": p.get("topics"),
                    "Followers": p.get("followers"),
                    "Average views": p.get("average_views"),
                    "Engagement rate": p.get("engagement_rate"),
                    "Price": p.get("price_amount"),
                    "Barter history": p[
                        "historical_barter_status"
                    ],
                    "Ranking score": p["score"],
                    "Why selected": p["rationale"],
                })

            st.dataframe(
                visible,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Profile URL": st.column_config.LinkColumn(
                        "Profile link",
                        display_text="Open profile",
                    ),
                },
            )

            st.download_button(
                "Download shortlist CSV",
                to_csv(rows),
                file_name="influencematch_shortlist.csv",
                mime="text/csv",
            )

            st.caption(
                "Ranking score is an internal heuristic, "
                "not a measured percentage of campaign success."
            )

            with st.expander(
                "Human review / approval",
                expanded=True,
            ):

                chosen = st.selectbox(
                    "Review creator",
                    options=range(len(rows)),
                    format_func=lambda i: (
                        f"{i + 1}. "
                        f"{rows[i].get('display_name') or rows[i]['account_key']}"
                    ),
                )

                p = rows[chosen]

                st.write(
                    f"**Source:** "
                    f"{p.get('first_source') or 'Unknown'}"
                )

                st.write(
                    f"**Data quality:** "
                    f"{p.get('stats_quality') or 'Unspecified'}"
                )

                st.write(
                    f"**Selection:** {p['rationale']}"
                )

                decision = st.radio(
                    "Decision",
                    [
                        "Needs verification",
                        "Approved",
                        "Rejected",
                    ],
                    horizontal=True,
                    key=f"decision_{p['account_key']}",
                )

                st.session_state["review"][
                    p["account_key"]
                ] = decision

                st.caption(
                    "Decisions are session-only. "
                    "Download the shortlist to retain results."
                )

            with st.expander("Selection audit"):
                st.json(counts)


elif page == "Browse database":

    st.subheader("Explore the influencer registry")

    term = st.text_input(
        "Search handle, account URL or niche"
    )

    platform = st.selectbox(
        "Platform",
        [
            "All",
            "Telegram",
            "VK",
            "YouTube",
            "TikTok",
            "Instagram",
            "Reddit",
            "Other",
        ],
    )

    limit = st.select_slider(
        "Rows shown",
        options=[25, 50, 100, 250, 500],
        value=50,
    )

    matching = [
        p for p in PROFILES
        if (
            platform == "All"
            or p.get("platform") == platform
        )
        and (
            not term
            or term.casefold() in " ".join(
                str(p.get(k) or "")
                for k in (
                    "account_key",
                    "display_name",
                    "topics",
                )
            ).casefold()
        )
    ]

    st.caption(
        f"Matching profiles: {len(matching):,}"
    )

    cols = [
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
        "selection_status",
        "first_source",
    ]

    st.dataframe(
        [
            {k: p.get(k) for k in cols}
            for p in matching[:limit]
        ],
        hide_index=True,
        use_container_width=True,
    )


elif page == "Past test results":

    st.subheader("Recorded validation history")

    db_path = (
        Path(__file__).parent
        / "data"
        / "influencers.sqlite"
    )

    with sqlite3.connect(
        f"file:{db_path.as_posix()}?mode=ro",
        uri=True,
    ) as con:

        con.row_factory = sqlite3.Row

        tests = [
            dict(x)
            for x in con.execute(
                "SELECT * FROM test_log ORDER BY test_id"
            )
        ]

    st.dataframe(
        tests,
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        "Archived university tests. "
        "Current campaigns are production requests."
    )


else:

    st.subheader("Data quality and responsible use")

    a, b, c = st.columns(3)

    a.metric(
        "Unique profiles",
        f"{len(PROFILES):,}",
    )

    b.metric(
        "Average views missing",
        f"{sum(p.get('average_views') is None for p in PROFILES):,}",
    )

    c.metric(
        "Excluded / review",
        f"{sum(p.get('selection_status') != 'ELIGIBLE_TO_SCREEN' for p in PROFILES):,}",
    )

    st.markdown(
        """
**Data limitations**

- Followers, views and prices come from uploaded files.
- Statistics are not automatically updated.
- Engagement rate is missing for many profiles.
- Location and brand safety are not independently verified.
- Historical barter activity is not a new agreement.
- Human verification is required before booking.
- Advertising platforms must comply with applicable law.
- Never publish private business databases publicly.
"""
    )

    st.markdown(
        """
<div class="safety">
  <strong>Human-in-the-loop.</strong>
  The app never contacts creators, books advertising,
  or approves brand safety automatically.
</div>
""",
        unsafe_allow_html=True,
    )
