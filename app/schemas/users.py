from pydantic import BaseModel, EmailStr, Field

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    mobile: str
    password: str = Field(min_length=6, max_length=128)
