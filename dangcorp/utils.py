def sanitize_log_input(input_string):
    """
    Sanitizes string inputs to prevent log injection by replacing newlines (\n)
    and carriage returns (\r) with spaces.
    """
    if input_string is None:
        return ""
    if not isinstance(input_string, str):
        input_string = str(input_string)
    return input_string.replace("\n", " ").replace("\r", " ")
