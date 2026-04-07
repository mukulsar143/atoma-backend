from enum import Enum


class Role(str, Enum):
    USER = "USER"
    BEAUTICIAN = "BEAUTICIAN"
    ADMIN = "ADMIN"

