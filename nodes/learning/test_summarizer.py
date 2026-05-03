from pydantic import BaseModel
from state import QAState
from models.test_learning import load_lessons, save_lessons, Lesson, LessonsLog


SUMMARIZE_PROMPT = """
You are a senior QA engineer maintaining a knowledge base of past pytest failures.

Below are the current lessons. Some may be duplicates or closely related.

Your job:
- Merge lessons that describe EXACTLY the same root mistake — same API misuse, same pattern
- When merging, keep the most concrete and actionable fix, sum the frequencies
- Keep ALL lessons that describe distinct mistakes, even if they are specific
- Do NOT generalise or paraphrase lessons into vague rules — specificity is valuable
- Do NOT drop lessons just because they seem rare or narrow

Lessons:
{lessons_markdown}
"""

# ── Structured output schema ───────────────────────────────────────────────────

class SummarizedLesson(BaseModel):
    pattern: str
    mistake: str
    fix: str
    frequency: int


class SummarizedLog(BaseModel):
    lessons: list[SummarizedLesson]


# ── Node ───────────────────────────────────────────────────────────────────────

def lessons_summarizer(state: QAState) -> dict:
    log = load_lessons()

    summarizer = state.llm_chats.judge_llm.with_structured_output(SummarizedLog)
    result: SummarizedLog = summarizer.invoke(
        SUMMARIZE_PROMPT.format(lessons_markdown=log.to_markdown())
    )

    # Rebuild log from structured output — no markdown parsing involved
    new_log = LessonsLog(
        lessons=[
            Lesson(
                id=idx + 1,
                pattern=l.pattern,
                mistake=l.mistake,
                fix=l.fix,
                frequency=l.frequency,
            )
            for idx, l in enumerate(result.lessons)
        ]
    )

    save_lessons(new_log)
    return {}