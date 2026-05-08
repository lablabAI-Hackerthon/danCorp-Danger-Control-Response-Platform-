def sanitize_log_input(input_string):
    """
    Sanitize log input to prevent CRLF log injection.
    Replaces newlines (\n) and carriage returns (\r) with spaces.
    """
    if not isinstance(input_string, str):
        return input_string
    return input_string.replace('\n', ' ').replace('\r', ' ')
