def sanitize_log_input(input_string):
    """
    Sanitizes string inputs intended for logging by replacing newlines (\n)
    and carriage returns (\r) with spaces to prevent log injection.
    """
    if not isinstance(input_string, str):
        return input_string
    return input_string.replace('\r', ' ').replace('\n', ' ')
