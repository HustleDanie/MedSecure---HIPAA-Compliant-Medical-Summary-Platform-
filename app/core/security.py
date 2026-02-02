from fastapi import Depends, HTTPException, Header
from app.core.config import settings

def require_role(role: str):
    def _checker(x_user: str = Header(default="")):
        if role == "admin" and x_user not in settings.rbac_admin_users:
            raise HTTPException(status_code=403, detail="Admin access required")
        if role == "editor" and x_user not in settings.rbac_admin_users + settings.rbac_editor_users:
            raise HTTPException(status_code=403, detail="Editor access required")
        if role == "viewer" and x_user not in settings.rbac_admin_users + settings.rbac_editor_users + settings.rbac_viewer_users:
            raise HTTPException(status_code=403, detail="Viewer access required")
        return x_user
    return _checker
