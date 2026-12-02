# Session Ownership

Request handlers should use `Depends(get_db)` plus `get_current_hospital`, which stamps tenant and membership context onto the request session.

Code that opens its own database session outside request dependencies, such as workers, CLI scripts, and stream loops, must use `tenant_session(hospital_id, role=..., is_active=...)` from `app.db.session` when operating inside one known hospital.

System workers that first need to claim rows across hospitals may use `system_session()` only for that unscoped claim step, then re-enter `tenant_context(...)` or `tenant_session(...)` before processing tenant-owned data. Direct `SessionLocal()` use is kept private to `app.db.session` so tenant-scoped ORM reads and writes always have an explicit hospital boundary.
