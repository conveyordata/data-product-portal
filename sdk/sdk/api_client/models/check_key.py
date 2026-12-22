from enum import StrEnum


class CheckKey(StrEnum):
    ABOUT = "about"
    DESCRIPTION = "description"
    PUBLISHED_OUTPUT_PORT = "published_output_port"
    REPORTED_QUALITY = "reported_quality"

    def __str__(self) -> str:
        return str(self.value)
