"""Tests for the image index in words."""

from __future__ import annotations

from imageSearchWorkbench.models.imageIndex import IndexCoverage, IndexPhase, IndexProgress
from imageSearchWorkbench.services.imageIndex import indexText
from imageSearchWorkbench.services.imageIndex.modelFiles import clipVitB32


def coverage(total: int, described: int, unreadable: int = 0, installed: bool = True) -> str:
    return indexText.describeCoverage(IndexCoverage(total, described, unreadable), clipVitB32,
                                      installed)


def testDurationsAreRoundedTheWayPeopleSayThem() -> None:
    assert indexText.durationText(20) == "less than a minute"
    assert indexText.durationText(70) == "about 1 minute"
    assert indexText.durationText(40 * 60) == "about 40 minutes"
    assert indexText.durationText(3 * 3600) == "about 3 hours"


def testCoverageSaysHowManyAreIndexed() -> None:
    assert coverage(0, 0) == "No images in the search folders to index."
    assert coverage(6242, 0) == "None of the 6,242 images in the search folders are indexed yet."
    assert coverage(6242, 4812) == "4,812 of the 6,242 images in the search folders are indexed."
    assert coverage(6242, 6242) == "All 6,242 images in the search folders are indexed."
    assert coverage(1, 1) == "The image in the search folders is indexed."


def testCoverageMentionsUnreadableFiles() -> None:
    assert coverage(10, 9, 1).endswith(" 1 file could not be read as a picture.")
    assert coverage(10, 7, 3).endswith(" 3 files could not be read as pictures.")


def testCoverageWarnsOfTheDownloadOnlyWhileThereIsWorkForTheModel() -> None:
    assert coverage(10, 0, installed=False).endswith(
        "Indexing them first downloads the AI model, CLIP ViT-B/32 (352 MB).")
    assert "downloads" not in coverage(10, 9, 1, installed=False)
    assert "downloads" not in coverage(10, 0, installed=True)


def testProgressSaysWhatIsGoingOn() -> None:
    assert indexText.describeProgress(IndexProgress(
        IndexPhase.downloading, 351_685_709, 120_000_000)) == (
        "Downloading the AI model: 120 MB of 352 MB")
    assert indexText.describeProgress(IndexProgress(
        IndexPhase.describing, 6242, 4812, secondsLeft=25 * 60)) == (
        "Indexing images: 4,812 of 6,242, about 25 minutes left")
    assert indexText.describeProgress(IndexProgress(IndexPhase.describing, 10, 1)) == (
        "Indexing images: 1 of 10")


def testTheOutcomeSaysWhatWasDoneAndHowToCarryOn() -> None:
    stopped = indexText.describeOutcome(IndexProgress(
        IndexPhase.stopped, 6242, 1200, describedNow=300, seconds=600))
    assert stopped.startswith("Indexing stopped, with 1,200 of the 6,242 images")
    assert stopped.endswith("Index Images carries on where it stopped.")
    assert "carries on where it stopped" in stopped
    assert indexText.describeOutcome(IndexProgress(
        IndexPhase.finished, 8, 8, describedNow=8, seconds=30)) == (
        "Indexed 8 images in less than a minute. All 8 images in the search folders are "
        "indexed.")
    assert indexText.describeOutcome(IndexProgress(
        IndexPhase.finished, 8, 8, describedNow=7, unreadable=1, seconds=30)) == (
        "Indexed 7 images in less than a minute. 1 file could not be read as a picture.")
    assert indexText.describeOutcome(IndexProgress(IndexPhase.finished, 8, 8)) == (
        "Every image in the search folders was already indexed.")


def testTheDownloadQuestionSaysWhatWhereAndThatImagesStayHere() -> None:
    question = indexText.downloadQuestion(clipVitB32)
    for part in ("CLIP ViT-B/32", "352 MB", "huggingface.co", "never sent anywhere"):
        assert part in question


def testWithDescribeItTheCoverageSaysTheTextHalfIsStillToDownload() -> None:
    text = list(clipVitB32.text.files())
    line = indexText.describeCoverage(IndexCoverage(10, 10, 0), clipVitB32, True, text)
    assert line == ("All 10 images in the search folders are indexed. Describe It also needs "
                    "the AI model's text half (255 MB): Index Images downloads it first.")
    assert indexText.describeCoverage(IndexCoverage(10, 10, 0), clipVitB32, True, []) == (
        "All 10 images in the search folders are indexed.")


def testTheDownloadQuestionSaysWhichHalvesAndTheirSize() -> None:
    text = list(clipVitB32.text.files())
    textOnly = indexText.downloadQuestion(clipVitB32, text)
    assert textOnly.startswith("Describe It needs the text half of the AI model, CLIP ViT-B/32")
    assert "255 MB" in textOnly and "what you search for, are never sent anywhere" in textOnly
    both = indexText.downloadQuestion(clipVitB32, [clipVitB32.imageFile, *text])
    assert "and Describe It needs its text half too" in both and "607 MB" in both
