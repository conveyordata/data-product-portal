from app.assistant.docs import DocsIndex, get_docs_index, read_sections
from app.settings import settings


def test_read_sections__links_to_the_heading_and_skips_code(tmp_path):
    page = tmp_path / "concepts" / "ports" / "ports.md"
    page.parent.mkdir(parents=True)
    page.write_text(
        "---\ntitle: Ports\n---\n# Ports\nIntro\n\n"
        "## 🧱 Who may ask?\nEveryone\n```bash\n# not a heading\n```\n"
        "## Fixes\nOne\n## Fixes\nTwo\n"
    )

    sections = list(read_sections(tmp_path))

    assert [(s.page, s.heading, s.url) for s in sections] == [
        ("Ports", "Ports", f"{settings.DOCS_URL}/concepts/ports"),
        (
            "Ports",
            "🧱 Who may ask?",
            f"{settings.DOCS_URL}/concepts/ports#-who-may-ask",
        ),
        ("Ports", "Fixes", f"{settings.DOCS_URL}/concepts/ports#fixes"),
        ("Ports", "Fixes", f"{settings.DOCS_URL}/concepts/ports#fixes-1"),
    ]
    assert "# not a heading" in sections[1].text


def test_read_sections__skips_the_release_notes(tmp_path):
    (tmp_path / "release-notes.md").write_text("# Release Notes\n## 0.9.0\nNew\n")

    assert list(read_sections(tmp_path)) == []


def test_search__without_docs():
    assert DocsIndex([]).search("anything", 5) == []


def test_search__finds_the_portal_docs():
    urls = [s.url for s in get_docs_index().search("What is an Exploration?", 3)]
    assert f"{settings.DOCS_URL}/concepts/explorations" in urls
