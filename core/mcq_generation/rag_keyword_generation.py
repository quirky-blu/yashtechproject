def generate_search_plan(
    mastery,
    history,
    profile,
    next_topic,
):
    """
    Returns a validated routing dictionary.
    """

    prompt = build_router_prompt(
        mastery,
        history,
        profile,
        next_topic,
    )

    response = send_llm_prompt(
        user_prompt=prompt,
        system_prompt=SYSTEM_PROMPT,
        temp=0.2,
    )

    try:
        plan = json.loads(response)
    except Exception:
        raise ValueError("Router returned invalid JSON")

    if "dbs_to_search" not in plan:
        raise ValueError("Missing dbs_to_search")

    # keep only requested dbs
    cleaned = {"dbs_to_search": []}

    total_topics = 0

    for db in plan["dbs_to_search"]:

        if db not in DB_NAMES:
            # unknown database
            continue

        topics = plan.get(db, [])

        if not isinstance(topics, list):
            continue

        # trim to remaining budget
        remaining = 5 - total_topics

        if remaining <= 0:
            break

        topics = topics[:remaining]

        cleaned["dbs_to_search"].append(db)
        cleaned[db] = topics

        total_topics += len(topics)

    return cleaned

import json

from core.utility.utils import send_llm_prompt


SYSTEM_PROMPT = """
You are an expert educational retrieval planner.

Your ONLY task is to decide:

1. Which vector databases should be searched.
2. Which semantic search phrases should be used.

Rules:

- Return ONLY valid JSON.
- No markdown.
- No explanation.
- Maximum 3 search phrases TOTAL.
- Each search phrase should be 2-6 words.
- Choose the minimum number of databases required.
- Prefer specific concepts instead of broad subjects.
- Never invent database names.
"""


DB_NAMES = {
    "biology",
    "physics",
    "mathematics",
    "chemistry",
    "computer_science",
}

DB_INFO = """
Available Databases

biology
- biology
- anatomy
- genetics
- microbiology
- ecology
- evolution
- DNA
- RNA
- cell biology
- physiology

physics
- mechanics
- optics
- thermodynamics
- electricity
- magnetism
- waves
- modern physics

mathematics
- algebra
- geometry
- trigonometry
- calculus
- probability
- statistics

chemistry
- organic chemistry
- inorganic chemistry
- physical chemistry
- reactions
- bonding

computer_science
- programming
- algorithms
- data structures
- operating systems
- databases
- networking
- machine learning
- computer architecture
"""


def build_router_prompt(
    mastery,
    history,
    profile,
    next_topic,
):
    return f"""
Student Profile
---------------
{profile}

Mastery
--------
{mastery}

Previous Questions
------------------
{history}

Target Topic
------------
{next_topic}

{DB_INFO}

Return JSON in EXACTLY this format:

{{
    "dbs_to_search":[
        "physics",
        "mathematics"
    ],

    "physics":[
        "Newton's Laws",
        "Momentum"
    ],

    "mathematics":[
        "Vectors"
    ]
}}

Requirements

- max 5 search phrases total
- databases must exist
- phrases should be concise
- phrases should match concepts likely to retrieve useful MCQs
"""