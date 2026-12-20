"""The image index in words: how much is described, how a run is going, how it went."""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import (
    ImageModel,
    IndexCoverage,
    IndexPhase,
    IndexProgress,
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


def allDescribed(total: int) -> str:
    return ("The image in the search folders is described." if total == 1
            else f"All {total:,} images in the search folders are described.")


def describeCoverage(coverage: IndexCoverage, model: ImageModel, installed: bool) -> str:
    total, described = coverage.total, coverage.described
    if total == 0:
        return "No images in the search folders to describe."
    if described == total:
        text = allDescribed(total)
    elif described == 0:
        text = f"None of the {imagesText(total)} in the search folders are described yet."
    else:
        text = f"{described:,} of the {imagesText(total)} in the search folders are described."
    text += unreadableText(coverage.unreadable)
    if described + coverage.unreadable < total and not installed:
        text += (f" Describing them first downloads the AI model, {model.name} "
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
            text = f"Describing images: {progress.done:,} of {progress.total:,}"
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
            return "Describing stopped."
        return (f"Describing stopped, with {progress.done:,} of the {imagesText(progress.total)} "
                f"in the search folders described ({now:,} just now, in {took}). "
                "Describe Images carries on where it stopped.")
    if now == 0:
        return ("Every image in the search folders was already described."
                + unreadableText(progress.unreadable))
    if progress.unreadable:
        return f"Described {imagesText(now)} in {took}." + unreadableText(progress.unreadable)
    return f"Described {imagesText(now)} in {took}. " + allDescribed(progress.total)


def describeModelError(error: Exception, model: ImageModel) -> str:
    folder = appConfig.modelsDir / model.id
    return (f"The AI model, {model.name}, could not be started: {error}\n\n"
            f"Its file may be damaged. Delete the folder {folder}, then press Describe "
            "Images to download it again.")


def downloadQuestion(model: ImageModel) -> str:
    return (f"Describing images needs an AI model, {model.name}, that is not on this "
            f"computer yet.\n\nDownload it now? It is {megabytes(model.imageFile.size)}, from "
            f"{model.source}, and is downloaded once. From then on it runs on this computer: "
            "your images are never sent anywhere.")


def describeStoreError(error: Exception, databasePath: object) -> str:
    return (f"The image descriptions kept in {databasePath} could not be read or saved: "
            f"{error}\n\nIf another copy of the app is describing images, let it finish "
            "first. Otherwise check there is room on the drive; deleting the file starts the "
            "descriptions over, from the first image.")
