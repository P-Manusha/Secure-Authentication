from typing import Annotated

from pydantic import AfterValidator, Field


def strong_password(value: str) -> str:
    checks = (str.islower, str.isupper, str.isdigit)
    if not all(any(check(c) for c in value) for check in checks):
        raise ValueError("Use upper case, lower case and a digit")
    return value


Password = Annotated[str, Field(min_length=12, max_length=128),
                     AfterValidator(strong_password)]
CodeText = Annotated[str, Field(pattern=r"^[0-9]{8}$")]
