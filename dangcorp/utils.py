def sanitize_log_input(text: str) -> str:
    """
    Sanitizes external input for logging by replacing newlines and carriage returns with spaces.
    This prevents CRLF log injection vulnerabilities.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    return text.replace("\n", " ").replace("\r", " ")
