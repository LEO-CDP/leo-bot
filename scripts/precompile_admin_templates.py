from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_SOURCES = (
    ROOT / "resources/templates/admin/views/dashboard-templates.html",
    ROOT / "resources/templates/admin/views/survey-templates.html",
)
OUTPUT = ROOT / "resources/js/admin/templates.precompiled.js"
TEMPLATE_PATTERN = re.compile(
    r'<template id="([^"]+)">\s*(.*?)\s*</template>',
    re.DOTALL,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="leobot-handlebars-") as temp_dir:
        temp_path = Path(temp_dir)
        template_files: list[Path] = []
        for source in TEMPLATE_SOURCES:
            text = source.read_text(encoding="utf-8")
            for template_id, content in TEMPLATE_PATTERN.findall(text):
                template_file = temp_path / f"{template_id}.handlebars"
                template_file.write_text(content, encoding="utf-8")
                template_files.append(template_file)

        subprocess.run(
            [
                "npx",
                "--yes",
                "handlebars",
                *map(str, sorted(template_files)),
                "--extension",
                "handlebars",
                "--namespace",
                "Handlebars.templates",
                "--min",
                "--output",
                str(OUTPUT),
            ],
            cwd=temp_path,
            check=True,
        )

    print(f"Precompiled {len(template_files)} templates to {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
