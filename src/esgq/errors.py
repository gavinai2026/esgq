"""Expected failures raised by esgq."""


class ESGQError(Exception):
    """Base class for failures a caller can show to a person."""


class IngestError(ESGQError):
    """A questionnaire or evidence file could not be read."""


class LLMError(ESGQError):
    """The language model request failed or was not configured."""


class ExportError(ESGQError):
    """An answer set could not be written."""
