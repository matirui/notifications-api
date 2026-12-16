from fastapi import HTTPException, status


class UserNotFound(HTTPException):
    def __init__(self):
        super().__init__(status.HTTP_404_NOT_FOUND, "User not found")


class EmailTaken(HTTPException):
    def __init__(self):
        super().__init__(status.HTTP_409_CONFLICT, "Email is already taken")


class UserNameTaken(HTTPException):
    def __init__(self):
        super().__init__(status.HTTP_409_CONFLICT, "User name is already taken")


class LoginFailed(HTTPException):
    def __init__(self):
        super().__init__(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")


class InvalidToken(HTTPException):
    def __init__(self):
        super().__init__(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
