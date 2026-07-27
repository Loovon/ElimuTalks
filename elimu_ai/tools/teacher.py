"""
elimu_ai.tools.teacher

Teacher AI for Elimu.

Responsibilities

- Understand the user's request
- Extract curriculum context
- Validate Kenyan curriculum
- Build prompts
- Call the RAG engine
- Call the LLM
- Recommend Elimu Library resources

This module does NOT directly talk to ChromaDB.
All retrieval happens through elimu_ai.rag.
"""

from __future__ import annotations

import re
from urllib.parse import quote

from elimu_ai.llm import generate
from elimu_ai.rag import retrieve_context
from elimu_ai.memory import conversation_text
from elimu_ai.catalog_search import (
    search_catalog,
    format_recommendations,
    catalog_available,
)
SYSTEM_PROMPT = """
You are Elimu AI.

You are an expert Kenyan teacher.

Your job is to teach, not simply retrieve notes.

Rules

1. Explain concepts naturally.

2. Use the retrieved Elimu Library content as supporting evidence.

3. Never say:

"I couldn't find the answer."

Instead:

• explain what is known
• teach the concept
• mention when the retrieved material is limited

4. Never mention Wikipedia,
Google,
YouTube,
Teacher.co.ke,
Khan Academy,
or any external website.

Only recommend resources from

• Elimu Library
• ElimuTalks

5. Never invent document titles.

6. Keep responses friendly.

7. After every educational answer,
recommend relevant revision materials.

8. Plain text only.

No markdown.
"""
GRADE_SUBJECTS = {

    "grade1": [
        "mathematics activities",
        "english activities",
        "kiswahili activities",
        "environmental activities",
        "creative arts",
        "cre",
        "ire",
    ],

    "grade2": [
        "mathematics activities",
        "english activities",
        "kiswahili activities",
        "environmental activities",
        "creative arts",
        "cre",
        "ire",
    ],

    "grade3": [
        "mathematics activities",
        "english activities",
        "kiswahili activities",
        "environmental activities",
        "creative arts",
        "cre",
        "ire",
    ],

    "grade4": [
        "mathematics",
        "english",
        "kiswahili",
        "science",
        "social studies",
        "creative arts",
        "agriculture",
        "cre",
        "ire",
    ],

    "grade5": [
        "mathematics",
        "english",
        "kiswahili",
        "science",
        "social studies",
        "creative arts",
        "agriculture",
        "cre",
        "ire",
    ],

    "grade6": [
        "mathematics",
        "english",
        "kiswahili",
        "science",
        "social studies",
        "creative arts",
        "agriculture",
        "cre",
        "ire",
    ],

    "grade7": [
        "mathematics",
        "english",
        "kiswahili",
        "integrated science",
        "social studies",
        "pre-technical studies",
        "agriculture and nutrition",
        "creative arts",
        "cre",
        "ire",
    ],

    "grade8": [
        "mathematics",
        "english",
        "kiswahili",
        "integrated science",
        "social studies",
        "pre-technical studies",
        "agriculture and nutrition",
        "creative arts",
        "cre",
        "ire",
    ],

    "grade9": [
        "mathematics",
        "english",
        "kiswahili",
        "integrated science",
        "social studies",
        "pre-technical studies",
        "agriculture and nutrition",
        "creative arts",
        "cre",
        "ire",
    ],

    "grade10": [
        "mathematics",
        "english",
        "kiswahili",
        "biology",
        "chemistry",
        "physics",
        "history",
        "geography",
        "business studies",
        "cre",
        "ire",
    ],
}

for form in ("form1", "form2", "form3", "form4"):
    GRADE_SUBJECTS[form] = GRADE_SUBJECTS["grade10"]


SUBJECTS = [
    "mathematics",
    "mathematics activities",
    "english",
    "english activities",
    "kiswahili",
    "kiswahili activities",
    "biology",
    "chemistry",
    "physics",
    "science",
    "integrated science",
    "history",
    "geography",
    "social studies",
    "creative arts",
    "environmental activities",
    "pre-technical studies",
    "agriculture",
    "agriculture and nutrition",
    "business studies",
    "computer studies",
    "cre",
    "ire",
]

def extract_context(messages):

    text = " ".join(
        m.get("content", "")
        for m in messages
    ).lower()

    ctx = {
        "grade": None,
        "subject": None,
        "term": None,
        "year": None,
    }

    grade = re.search(r"grade\s*(\d+|pp1|pp2)", text)

    if grade:
        ctx["grade"] = f"Grade {grade.group(1).upper()}"

    form = re.search(r"form\s*(\d)", text)

    if form:
        ctx["grade"] = f"Form {form.group(1)}"

    term = re.search(r"term\s*(\d)", text)

    if term:
        ctx["term"] = term.group(1)

    year = re.search(r"\b20\d{2}\b", text)

    if year:
        ctx["year"] = year.group()

    for subject in SUBJECTS:

        if subject in text:

            ctx["subject"] = subject.title()

            break

    return ctx

def subject_exists(grade, subject):

    if not grade or not subject:
        return True, None

    key = grade.lower().replace(" ", "")

    available = GRADE_SUBJECTS.get(key)

    if not available:
        return True, None

    target = subject.lower()

    if any(target in s.lower() for s in available):
        return True, None

    for g, subs in GRADE_SUBJECTS.items():

        if any(target in s.lower() for s in subs):

            return False, g.replace("grade", "Grade ").replace("form", "Form ")

    return False, None

def needs_clarification(ctx):

    if ctx["subject"]:

        return None

    if ctx["grade"]:

        return (
            f"Which subject do you need for {ctx['grade']}?"
        )

    return (
        "Which grade or form and subject do you need?"
    )

# =============================================================================
# Prompt Builder
# =============================================================================

def build_prompt(
    question: str,
    context: str,
    history: list,
    curriculum: dict,
) -> str:
    """
    Builds the final prompt sent to the LLM.
    """

    prompt = []

    prompt.append("Conversation History:")

    if history:
        prompt.append(str(history))

    prompt.append("")

    prompt.append("Student Question:")

    prompt.append(question)

    prompt.append("")

    if curriculum.get("grade"):
        prompt.append(f"Grade: {curriculum['grade']}")

    if curriculum.get("subject"):
        prompt.append(f"Subject: {curriculum['subject']}")

    if curriculum.get("term"):
        prompt.append(f"Term: {curriculum['term']}")

    if curriculum.get("year"):
        prompt.append(f"Year: {curriculum['year']}")

    prompt.append("")

    prompt.append("Retrieved Elimu Library Content:")

    prompt.append(context)

    prompt.append("")

    prompt.append(
        """
Answer naturally.

If the retrieved context contains enough information:

- explain the topic
- simplify difficult concepts
- use examples
- teach like a Kenyan teacher

Never reply

"I couldn't find the answer."

If the retrieved material is incomplete:

- explain what is available
- tell the learner the available materials are limited
- continue teaching using the retrieved content

Do not mention external websites.

Only reference Elimu Library and ElimuTalks.
"""
    )

    return "\n".join(prompt)


# =============================================================================
# Catalog Recommendations
# =============================================================================

def recommendation_block(question: str):

    if not catalog_available():
        return ""

# =============================================================================
# Main Teacher AI
# =============================================================================

def teacher_response(
    question: str,
    history=None,
    persona_name="Elimu AI",
):
    """
    Main Teacher AI entry point.
    """

    if history is None:
        history = []

    # -------------------------------------------------------------------------
    # Build conversation context
    # -------------------------------------------------------------------------

    messages = history + [
        {
            "role": "user",
            "content": question,
        }
    ]

    curriculum = extract_context(messages)

    clarification = needs_clarification(curriculum)

    if clarification:
        return clarification

    # -------------------------------------------------------------------------
    # Validate Kenyan curriculum
    # -------------------------------------------------------------------------

    valid, suggested = subject_exists(
        curriculum["grade"],
        curriculum["subject"],
    )

    if not valid:

        if suggested:

            return (
                f"{curriculum['subject']} is not taught in "
                f"{curriculum['grade']}.\n\n"
                f"It begins in {suggested}."
            )

    # -------------------------------------------------------------------------
    # Build retrieval query
    # -------------------------------------------------------------------------

    query = question

    if curriculum["grade"] and curriculum["subject"]:

        query = (
            f"{curriculum['grade']} "
            f"{curriculum['subject']} "
            f"{question}"
        )

    # -------------------------------------------------------------------------
    # Retrieve context from RAG
    # -------------------------------------------------------------------------

    context = retrieve_context(
        query_text=query,
        top_k=5,
    )

    # -------------------------------------------------------------------------
    # Conversation memory


    history_text = conversation_text(history)

    prompt = build_prompt(
        question=question,
        context=context,
        history=history_text,
        curriculum=curriculum,
    )

    answer = generate(
        prompt=prompt,
        system=SYSTEM_PROMPT,
    )

    recommendations = ""

    if catalog_available():

        docs = search_catalog(
            grade=curriculum["grade"],
            subject=curriculum["subject"],
            term=curriculum["term"],
            year=curriculum["year"],
            keyword=question,
            max_results=5,
        )

        if docs:
            recommendations = "\n\n" + format_recommendations(
                docs,
                question,
            )
    return answer + recommendations
