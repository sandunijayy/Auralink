import re

def clean_quote(text, max_len=150):
    if not text:
        return ""
    text = re.sub(r'["\n]', '', text).strip()
    # Keep first sentence
    for end in ('.', '!', '?'):
        if end in text:
            text = text.split(end)[0] + end
            break
    text = text[:max_len].rsplit(' ', 1)[0]
    if not text.endswith(('.', '!', '?')):
        text += '.'
    return text.strip().capitalize()
