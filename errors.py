"""Custom exceptions for the drone routing system.

This module defines the exception hierarchy used throughout the project.
All project-specific exceptions derive from :class:`FlyInError`, allowing
callers to catch any domain error with a single ``except`` clause. Parsing
errors additionally carry the line number where the problem was detected.
"""


class FlyInError(Exception):
    """Base exception for all drone routing system errors.

    Catching this exception allows handling any error raised by the
    application's domain logic.
    """

    pass


class ParseError(FlyInError):
    """Exception raised when a parsing error occurs in an input file.

    Attributes:
        line_number: Line number in the input file where the error was
            detected.
        message: Human-readable description of the parsing error.
    """

    def __init__(self, line_number: int, message: str) -> None:
        """Initialize the parsing error.

        Args:
            line_number: Line number in the input file where the error was
                detected.
            message: Human-readable description of the parsing error.
        """
        self.line_number = line_number
        self.message = message
        super().__init__(f"Line {line_number}: {message}")
