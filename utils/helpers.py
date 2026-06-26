import re
from typing import List

def split_message(text: str, limit: int = 1900) -> List[str]:
    """Splits a long text into multiple messages of under 'limit' characters.
    It respects markdown code blocks, ensuring that if a code block is split,
    it is closed in the current chunk and re-opened with the appropriate language in the next chunk.
    """
    if len(text) <= limit:
        return [text]

    chunks = []
    lines = text.split("\n")
    current_chunk = ""
    in_code_block = False
    code_block_lang = ""

    for line in lines:
        # Check for code block toggles
        match = re.match(r"^```(\w*)", line)
        if match:
            if in_code_block:
                in_code_block = False
                code_block_lang = ""
            else:
                in_code_block = True
                code_block_lang = match.group(1)

        # Check if adding the line exceeds limit
        potential_chunk = current_chunk + ("\n" if current_chunk else "") + line
        
        # If adding this line exceeds the limit
        if len(potential_chunk) > limit:
            # Handle if currently in a code block: close the current block
            if in_code_block:
                current_chunk += "\n```"
            
            chunks.append(current_chunk)
            
            # Start the next chunk
            if in_code_block:
                # Re-open the code block in the next chunk
                current_chunk = f"```{code_block_lang}\n{line}"
            else:
                current_chunk = line
        else:
            current_chunk = potential_chunk

    if current_chunk:
        chunks.append(current_chunk)

    return chunks

def format_duration(seconds: float) -> str:
    """Format duration in seconds to a human-readable string."""
    seconds = int(seconds)
    periods = [
        ("year", 60 * 60 * 24 * 365),
        ("month", 60 * 60 * 24 * 30),
        ("day", 60 * 60 * 24),
        ("hour", 60 * 60),
        ("minute", 60),
        ("second", 1),
    ]

    strings = []
    for period_name, period_seconds in periods:
        if seconds >= period_seconds:
            period_value, seconds = divmod(seconds, period_seconds)
            has_s = "s" if period_value > 1 else ""
            strings.append(f"{period_value} {period_name}{has_s}")

    return ", ".join(strings) if strings else "0 seconds"

def clean_code_block(text: str) -> str:
    """Clean markdown code block wrappers if we need the raw content."""
    if text.startswith("```") and text.endswith("```"):
        # Strip the backticks and any language specifier
        lines = text.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines[-1] == "```":
            lines = lines[:-1]
        return "\n".join(lines)
    return text
