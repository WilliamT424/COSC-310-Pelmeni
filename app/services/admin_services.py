from app.schemas.user import Admin


def load_admin(record: dict) -> Admin:
    return Admin.model_validate(record)
