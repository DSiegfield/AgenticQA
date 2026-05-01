import os
from datetime import date
from pydantic import BaseModel, Field

LESSONS_DIR  = os.getenv("LESSONS_PATH", "data/lessons")
_JSON_PATH   = os.path.join(LESSONS_DIR, "lessons.json")
_MD_PATH     = os.path.join(LESSONS_DIR, "lessons.md")

SUMMARIZE_AFTER = int(os.getenv("LESSONS_SUMMARIZE_AFTER", 10))


class Lesson(BaseModel):
    id: int = 0
    date: str = Field(default_factory=lambda: date.today().isoformat())
    pattern: str
    mistake: str
    fix: str
    frequency: int = 1


class LessonsLog(BaseModel):
    lessons: list[Lesson] = []

    def add(self, lesson: Lesson) -> None:
        for existing in self.lessons:
            if existing.pattern.lower() == lesson.pattern.lower():
                existing.frequency += 1
                existing.fix = lesson.fix
                return
        lesson.id = len(self.lessons) + 1
        self.lessons.append(lesson)

    def to_markdown(self) -> str:
        if not self.lessons:
            return ""
        lines = ["# Test Writer Lessons\n"]
        for l in self.lessons:
            lines += [
                f"## [{l.id:03d}] {l.pattern}",
                f"- **Date:** {l.date}  **Seen:** {l.frequency}x",
                f"- **Mistake:** {l.mistake}",
                f"- **Fix:** {l.fix}",
                "",
            ]
        return "\n".join(lines)


def load_lessons() -> LessonsLog:
    if not os.path.exists(_JSON_PATH):
        return LessonsLog()
    with open(_JSON_PATH, "r", encoding="utf-8") as f:
        return LessonsLog.model_validate_json(f.read())


def save_lessons(log: LessonsLog) -> None:
    os.makedirs(LESSONS_DIR, exist_ok=True)
    with open(_JSON_PATH, "w", encoding="utf-8") as f:
        f.write(log.model_dump_json(indent=2))
    with open(_MD_PATH, "w", encoding="utf-8") as f:
        f.write(log.to_markdown())