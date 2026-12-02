"""Smart Crash Analyzer for Minecraft crash reports and latest.log."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

CLASS_VERSION_TO_JAVA = {
    52: "Java 8",
    55: "Java 11",
    61: "Java 17",
    65: "Java 21",
    66: "Java 22",
    67: "Java 23",
}


def analyze_crash(mc_dir: Path, console_lines: list[str] | None = None) -> dict[str, Any]:
    """Analyze newest crash-report and latest.log to identify root causes and suggest fixes."""
    sources: list[str] = []
    report_name = ""

    crash_dir = mc_dir / "crash-reports"
    if crash_dir.exists():
        reports = sorted(crash_dir.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
        if reports:
            report_name = reports[0].name
            try:
                sources.append(reports[0].read_text(encoding="utf-8", errors="replace")[:35000])
            except Exception:
                pass

    latest_log = mc_dir / "logs" / "latest.log"
    if latest_log.exists():
        try:
            text = latest_log.read_text(encoding="utf-8", errors="replace")
            sources.append(text[-35000:])
        except Exception:
            pass

    if console_lines:
        sources.append("\n".join(console_lines[-400:]))

    combined = "\n".join(sources)
    if not combined.strip():
        return {
            "found": False,
            "summary": "Файлы краша или логи пока отсутствуют.",
            "issues": [],
            "report_name": "",
        }

    issues: list[dict[str, Any]] = []

    # 1. Missing Fabric/Quilt/Forge/NeoForge dependency
    for pat in (
        r"Mod\s+'([^']+)'\s+\([^)]+\)\s+requires\s+(?:any\s+version\s+of\s+)?([a-zA-Z0-9_\- ]+?)(?:,|!|\s+which)",
        r"Missing\s+or\s+unsupported\s+mandatory\s+dependencies:\s*[\r\n]+\s*Mod ID:\s*'([^']+)'",
        r"Mod\s+([a-zA-Z0-9_\-]+)\s+requires\s+([a-zA-Z0-9_\-]+)",
        r"Could not find required mod:\s*([^\s\r\n]+)",
    ):
        for m in re.finditer(pat, combined, flags=re.IGNORECASE):
            dep = m.group(2) if m.lastindex and m.lastindex >= 2 else m.group(1)
            dep = dep.strip(" '\".,!")
            if dep and dep.lower() not in ("minecraft", "java", "fabricloader", "forge", "neoforge"):
                issues.append(
                    {
                        "severity": "error",
                        "title": f"Не хватает обязательного мода: {dep}",
                        "detail": m.group(0).strip()[:220],
                        "search_mod": dep,
                    }
                )

    # 2. Wrong Java version (UnsupportedClassVersionError)
    m_java = re.search(
        r"UnsupportedClassVersionError:.*?class file version\s+(\d+)\.\d+",
        combined,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if m_java:
        ver_num = int(m_java.group(1))
        java_name = CLASS_VERSION_TO_JAVA.get(ver_num, f"Java (class v{ver_num})")
        issues.append(
            {
                "severity": "error",
                "title": f"Неподходящая версия Java — требуется {java_name}",
                "detail": "В настройках сборки или лаунчера включите режим Java «Авто», либо выберите нужную версию Java вручную.",
                "search_mod": "",
            }
        )

    # 3. OutOfMemoryError
    if "java.lang.OutOfMemoryError" in combined:
        issues.append(
            {
                "severity": "error",
                "title": "Недостаточно оперативной памяти (OutOfMemoryError)",
                "detail": "Увеличьте выделение RAM в параметрах сборки или в общих настройках (рекомендуется 4096–8192 MB для модов).",
                "search_mod": "",
            }
        )

    # 4. Mixin / Mod crash culprit
    m_mixin = re.search(
        r"MixinApplyError:.*?from\s+([^\s:]+).*?(?:mod\s+([a-zA-Z0-9_\-]+))?",
        combined,
        flags=re.IGNORECASE,
    )
    if m_mixin:
        culprit = m_mixin.group(2) or m_mixin.group(1)
        issues.append(
            {
                "severity": "warn",
                "title": f"Конфликт Mixin ({culprit})",
                "detail": "Попробуйте обновить этот мод или проверить совместимость его версии с вашей версией Minecraft/лоадера.",
                "search_mod": culprit.split(".")[0] if "." not in culprit else "",
            }
        )

    # 5. GLFW / OpenGL / GPU driver
    if "GLFW error" in combined or "WGL: The driver does not appear to support OpenGL" in combined:
        issues.append(
            {
                "severity": "error",
                "title": "Ошибка графического драйвера / OpenGL (GLFW)",
                "detail": "Обновите драйверы видеокарты или отключите конфликтующие моды на рендеринг/шейдеры.",
                "search_mod": "",
            }
        )

    # 6. Suspected mod from Forge/Fabric crash header
    m_suspect = re.search(r"Suspected Mods?:\s*([^\r\n]+)", combined, flags=re.IGNORECASE)
    if m_suspect and m_suspect.group(1).strip().lower() not in ("none", "unknown"):
        issues.append(
            {
                "severity": "warn",
                "title": f"Подозреваемый мод в краше: {m_suspect.group(1).strip()}",
                "detail": "Если вылеты повторяются, временно отключите или обновите указанный мод.",
                "search_mod": "",
            }
        )

    # Deduplicate by title
    seen: set[str] = set()
    unique_issues = []
    for it in issues:
        if it["title"] not in seen:
            seen.add(it["title"])
            unique_issues.append(it)

    return {
        "found": True,
        "report_name": report_name,
        "summary": (
            f"Найдено возможных причин: {len(unique_issues)}"
            if unique_issues
            else "Явных конфликтов по шаблонам не обнаружено — проверьте строки ERROR в консоли."
        ),
        "issues": unique_issues,
    }
