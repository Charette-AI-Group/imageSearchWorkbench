"""The image index in words: how much is indexed, how a run is going, how it went.

The words say "index" where the code says "describe": the index holds
numbers, not words, and "describe" sent people looking for a place to type.
"""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import (
    ImageModel,
    IndexCoverage,
    IndexPhase,
    IndexProgress,
    ModelFile,
)
from imageSearchWorkbench.services.imageIndex.modelFiles import megabytes


def imagesText(count: int) -> str:
    return f"{count:,} image" if count == 1 else f"{count:,} images"


def durationText(seconds: float) -> str:
    """'less than a minute', 'about 1 minute', 'about 40 minutes', 'about 2 hours'."""
    minutes = round(seconds / 60)
    if minutes < 1:
        return "less than a minute"
    if minutes < 90:
        return "about 1 minute" if minutes == 1 else f"about {minutes} minutes"
    return f"about {round(minutes / 60)} hours"


def unreadableText(count: int) -> str:
    if not count:
        return ""
    return (" 1 file could not be read as a picture." if count == 1
            else f" {count:,} files could not be read as pictures.")


def allIndexed(total: int) -> str:
    return ("The image in the search folders is indexed." if total == 1
            else f"All {total:,} images in the search folders are indexed.")


def describeCoverage(coverage: IndexCoverage, model: ImageModel, installed: bool,
                     textMissing: list[ModelFile] | None = None) -> str:
    """How much is indexed, and what Index Images will download first.

    `textMissing`: the text half's files not here yet, when Describe It is chosen.
    """
    text = imagesCoverage(coverage, model, installed)
    if textMissing:
        text += (f" Describe It also needs the AI model's text half "
                 f"({megabytes(sum(file.size for file in textMissing))}): Index Images "
                 "downloads it first.")
    return text


def imagesCoverage(coverage: IndexCoverage, model: ImageModel, installed: bool) -> str:
    total, described = coverage.total, coverage.described
    if total == 0:
        return "No images in the search folders to index."
    if described == total:
        text = allIndexed(total)
    elif described == 0:
        text = f"None of the {imagesText(total)} in the search folders are indexed yet."
    else:
        text = f"{described:,} of the {imagesText(total)} in the search folders are indexed."
    text += unreadableText(coverage.unreadable)
    if described + coverage.unreadable < total and not installed:
        text += (f" Indexing them first downloads the AI model, {model.name} "
                 f"({megabytes(model.imageFile.size)}).")
    return text


def describeProgress(progress: IndexProgress) -> str:
    match progress.phase:
        case IndexPhase.downloading:
            return (f"Downloading the AI model: {megabytes(progress.done)} of "
                    f"{megabytes(progress.total)}")
        case IndexPhase.listing:
            return "Finding the images in the search folders..."
        case IndexPhase.loading:
            return "Starting the AI model..."
        case IndexPhase.describing:
            text = f"Indexing images: {progress.done:,} of {progress.total:,}"
            if progress.secondsLeft is not None:
                text += f", {durationText(progress.secondsLeft)} left"
            return text
    return describeOutcome(progress)


def describeOutcome(progress: IndexProgress) -> str:
    """How a run went, in a sentence for the status bar."""
    now = progress.describedNow
    took = durationText(progress.seconds).removeprefix("about ")
    if progress.phase == IndexPhase.stopped:
        if progress.total == 0:
            return "Indexing stopped."
        return (f"Indexing stopped, with {progress.done:,} of the {imagesText(progress.total)} "
                f"in the search folders indexed ({now:,} just now, in {took}). "
                "Index Images carries on where it stopped.")
    if now == 0:
        return ("Every image in the search folders was already indexed."
                + unreadableText(progress.unreadable))
    if progress.unreadable:
        return f"Indexed {imagesText(now)} in {took}." + unreadableText(progress.unreadable)
    return f"Indexed {imagesText(now)} in {took}. " + allIndexed(progress.total)


def describeModelError(error: Exception, model: ImageModel) -> str:
    folder = appConfig.modelsDir / model.id
    return (f"The AI model, {model.name}, could not be started: {error}\n\n"
            f"Its file may be damaged. Delete the folder {folder}, then press Index "
            "Images to download it again.")


def downloadQuestion(model: ImageModel, files: list[ModelFile] | None = None) -> str:
    """Asked before a run downloads `files` (the image half's, by default)."""
    files = [model.imageFile] if files is None else files
    size = megabytes(sum(file.size for file in files))
    if model.imageFile not in files:
        need = (f"Describe It needs the text half of the AI model, {model.name}, which is "
                "not on this computer yet")
    elif len(files) > 1:
        need = (f"Indexing images needs an AI model, {model.name}, that is not on this "
                "computer yet, and Describe It needs its text half too")
    else:
        need = (f"Indexing images needs an AI model, {model.name}, that is not on this "
                "computer yet")
    return (f"{need}.\n\nDownload it now? It is {size}, from {model.source}, and is "
            "downloaded once. From then on it runs on this computer: your images, and what "
            "you search for, are never sent anywhere.")


def describeStoreError(error: Exception, databasePath: object) -> str:
    return (f"The image index kept in {databasePath} could not be read or saved: "
            f"{error}\n\nIf another copy of the app is indexing images, let it finish "
            "first. Otherwise check there is room on the drive; deleting the file starts the "
            "index over, from the first image.")
