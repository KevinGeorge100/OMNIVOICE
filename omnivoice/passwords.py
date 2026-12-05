"""Password policy beyond length (OV-052).

Applied when a password is set (setup, member create or reset, self-service change, offline reset),
never at sign-in, so accounts created before the policy can still sign in and then change it.
"""
import re

MIN_LENGTH = 12
MAX_LENGTH = 128

# Common choices that satisfy a 12-character minimum. Compared after lowercasing and removing
# trailing digits and symbols, so "Password1234!" matches "password".
_COMMON = frozenset("""
password passw0rd p4ssword letmein welcome qwerty qwertyuiop qwertyuiopasdf qwertyuiopasdfghjkl
asdfghjkl asdfghjklzxcv zxcvbnm abcdefgh abcdefghijkl iloveyou admin administrator administrator1
changeme default secret master dragon monkey football baseball sunshine princess superman trustno
whatever freedom shadow michael jennifer hunter123 starwars computer internet login passphrase
omnivoice voicereceptionist receptionist
""".split())

_SEQUENCES = ("0123456789" * 2, "abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm")


def _is_sequence(text: str) -> bool:
    if len(text) < 8:
        return False
    for source in _SEQUENCES:
        if text in source or text in source[::-1]:
            return True
    return False


def weakness(password: str, email: str = "") -> str | None:
    """Return why a password is refused, or None when it is acceptable."""
    lowered = password.lower()
    stripped = re.sub(r"[\d\W_]+$", "", lowered)
    if lowered in _COMMON or stripped in _COMMON:
        return "That password is too common. Choose something less guessable."
    if len(set(lowered)) <= 3:
        return "That password repeats too few distinct characters."
    if re.fullmatch(r"[\d\s]+", lowered) and (_is_sequence(lowered.replace(" ", "")) or len(set(lowered)) <= 4):
        return "That password is a simple number pattern."
    if _is_sequence(lowered):
        return "That password is a keyboard or alphabet sequence."
    email = email.strip().lower()
    if email:
        local = email.split("@", 1)[0]
        if email in lowered or (len(local) >= 4 and local in lowered):
            return "The password must not contain the account's email address."
    return None
