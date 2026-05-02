from pydantic import BaseModel
from state import QAState
from models.test_learning import load_lessons, save_lessons, Lesson, LessonsLog


SUMMARIZE_PROMPT = """
You are a senior QA engineer maintaining a knowledge base of past pytest failures.

Below are the current lessons. Some may be duplicates or closely related.

Your job:
- Merge lessons that describe the same root mistake into one, keeping the clearest fix
- Keep ALL distinct lessons — do not drop anything that is genuinely different
- Update frequency to the sum of merged entries
- Return the full deduplicated list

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