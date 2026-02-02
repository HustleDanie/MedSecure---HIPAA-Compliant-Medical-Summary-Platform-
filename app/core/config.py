from pydantic import BaseModel
import os

# Default demo users for development
DEFAULT_EDITOR_USERS = ["editor@example.com", "demo@medsecure.com", "test@test.com"]
DEFAULT_VIEWER_USERS = ["viewer@example.com"]
DEFAULT_ADMIN_USERS = ["admin@medsecure.com"]

class Settings(BaseModel):
    app_env: str = os.getenv("APP_ENV", "local")
    app_name: str = os.getenv("APP_NAME", "MedSecure")
    mongo_uri: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    mongo_db: str = os.getenv("MONGO_DB", "medsecure")
    encryption_key: str = os.getenv("ENCRYPTION_KEY", "")
    llm_model_path: str = os.getenv("LLM_MODEL_PATH", "models/llama3-medsecure")
    hf_token: str = os.getenv("HF_TOKEN", "")
    rbac_admin_users: list[str] = (
        os.getenv("RBAC_ADMIN_USERS", "").split(",") 
        if os.getenv("RBAC_ADMIN_USERS") 
        else DEFAULT_ADMIN_USERS
    )
    rbac_editor_users: list[str] = (
        os.getenv("RBAC_EDITOR_USERS", "").split(",") 
        if os.getenv("RBAC_EDITOR_USERS") 
        else DEFAULT_EDITOR_USERS
    )
    rbac_viewer_users: list[str] = (
        os.getenv("RBAC_VIEWER_USERS", "").split(",") 
        if os.getenv("RBAC_VIEWER_USERS") 
        else DEFAULT_VIEWER_USERS
    )

settings = Settings()
