"""Tests for finding a section of the user manual by its heading."""

from __future__ import annotations

import re

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import manualSections
from imageSearchWorkbench.ui.searchParameters.fileNameBox import manualSection


def testASectionIsNamedTheWayGitHubNamesTheHeading() -> None:
    assert manualSections.sectionOf("File Name Contains") == "file-name-contains"
    assert manualSections.sectionOf("The **Search** Tab: Step 2") == "the-search-tab-step-2"
    assert manualSections.sectionOf("Help > About") == "help--about"


def testHeadingsInCodeAreNotHeadings() -> None:
    text = "# Manual\n\n```\n# not a heading\n```\n\n## Image Descriptions ##\n"
    assert [(heading.level, heading.text) for heading in manualSections.headingsOf(text)] == [
        (1, "Manual"), (2, "Image Descriptions")]


def testTheHeadingForASectionIsFound() -> None:
    text = "# Manual\n\n### File Name Contains\n\nText.\n"
    assert manualSections.headingFor(text, "file-name-contains").text == "File Name Contains"
    assert manualSections.headingFor(text, "nowhere") is None


def testThePublishedManualIsOpenedAtTheSection() -> None:
    url = "https://example.invalid/manual/README.md"
    assert manualSections.sectionUrl(url, "file-name-contains") == f"{url}#file-name-contains"
    assert manualSections.sectionUrl(url + "#old", "") == url


def testTheManualHasTheSectionTheDetailsLinkOpens() -> None:
    manual = appConfig.manualPath.read_text(encoding="utf-8")
    assert manualSections.headingFor(manual, manualSection) is not None


def testEveryLinkWithinTheManualLeadsToAHeading() -> None:
    manual = appConfig.manualPath.read_text(encoding="utf-8")
    sections = {heading.section for heading in manualSections.headingsOf(manual)}
    links = re.findall(r"\]\(#([^)]+)\)", manual)
    assert links and set(links) <= sections, set(links) - sections
