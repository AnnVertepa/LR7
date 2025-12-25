from fastapi import FastAPI, HTTPException, Query, Path, status, Depends
from typing import Optional, List
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import Session, mapped_column, Mapped
from sqlalchemy.types import Integer, String, Text
from pydantic import BaseModel, Field, validator
import datetime

from app.database import Base, get_db, engine

class TaskCreate(BaseModel):
    title: str = Field(..., min_length=3)
    details: Optional[str] = None
    is_done: bool = False
    priority: int = Field(1, ge=1, le=3)
    due_date: Optional[str] = None

    @validator('title')
    def validate_title(cls, v):
        v = v.strip()
        if len(v) < 3:
            raise ValueError('Title must be at least 3 characters after trimming')
        return v

    @validator('due_date')
    def validate_due_date(cls, v):
        if v is not None:
            try:
                datetime.datetime.fromisoformat(v.replace('Z', '+00:00'))
            except ValueError:
                raise ValueError('due_date must be in valid ISO 8601 format')
        return v

class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3)
    details: Optional[str] = None
    is_done: Optional[bool] = None
    priority: Optional[int] = Field(None, ge=1, le=3)
    due_date: Optional[str] = None

    @validator('title')
    def validate_title(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 3:
                raise ValueError('Title must be at least 3 characters after trimming')
        return v

    @validator('due_date')
    def validate_due_date(cls, v):
        if v is not None:
            try:
                datetime.datetime.fromisoformat(v.replace('Z', '+00:00'))
            except ValueError:
                raise ValueError('due_date must be in valid ISO 8601 format')
        return v


class TaskResponse(BaseModel):
    id: int
    title: str
    details: Optional[str] = None
    is_done: bool
    priority: int
    due_date: Optional[str] = None
    created_at: str
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True

class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_done: Mapped[int] = mapped_column(Integer, default=0)
    priority: Mapped[int] = mapped_column(Integer, default=1)
    due_date: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[Optional[str]] = mapped_column(String, nullable=True)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="TODO List API")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/tasks", response_model=List[TaskResponse])
def list_tasks(
        db: Session = Depends(get_db),
        q: Optional[str] = Query(None, description="поиск в названии и описании"),
        is_done: Optional[bool] = Query(None, description="фильтр по статусу выполнения"),
        priority: Optional[int] = Query(None, description="фильтр по приоритету (1,2,3)", ge=1, le=3),
        due_before: Optional[str] = Query(None, description="задачи до указанной даты"),
        due_after: Optional[str] = Query(None, description="задачи после указанной даты"),
        sort: Optional[str] = Query(None, description="поле сортировки: created_at, due_date, priority"),
        order: Optional[str] = Query("asc", description="направление сортировки: asc или desc"),
        offset: int = Query(0, ge=0, description="смещение для пагинации"),
        limit: int = Query(50, ge=1, le=100, description="количество задач на странице"),
):
    if sort and sort not in ["created_at", "due_date", "priority"]:
        raise HTTPException(400, "поле сортировки должно быть created_at, due_date или priority")
    if order not in ["asc", "desc"]:
        raise HTTPException(400, "направление сортировки должно быть asc или desc")

    for date_param, date_value in [("due_before", due_before), ("due_after", due_after)]:
        if date_value:
            try:
                datetime.datetime.fromisoformat(date_value.replace('Z', '+00:00'))
            except ValueError:
                raise HTTPException(400, f"{date_param} должен быть в формате ISO 8601")

    stmt = select(Task)

    if q:
        search_term = f"%{q.lower()}%"
        stmt = stmt.where(or_(
            Task.title.ilike(search_term),
            Task.details.ilike(search_term)
        ))

    if is_done is not None:
        stmt = stmt.where(Task.is_done == (1 if is_done else 0))

    if priority is not None:
        stmt = stmt.where(Task.priority == priority)

    if due_before:
        stmt = stmt.where(Task.due_date <= due_before)

    if due_after:
        stmt = stmt.where(Task.due_date >= due_after)

    if sort == "created_at":
        stmt = stmt.order_by(Task.created_at.desc() if order == "desc" else Task.created_at.asc())
    elif sort == "due_date":
        stmt = stmt.order_by(Task.due_date.desc() if order == "desc" else Task.due_date.asc())
    elif sort == "priority":
        stmt = stmt.order_by(Task.priority.desc() if order == "desc" else Task.priority.asc())
    else:
        stmt = stmt.order_by(Task.created_at.asc())

    stmt = stmt.offset(offset).limit(limit)

    tasks = db.scalars(stmt).all()
    return tasks

@app.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(task_id: int = Path(ge=1, description="ID задачи"), db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "задача не найдена")
    return task

@app.post("/tasks", status_code=status.HTTP_201_CREATED, response_model=TaskResponse)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    now = datetime.datetime.now().isoformat()
    task = Task(
        title=payload.title,
        details=payload.details,
        is_done=1 if payload.is_done else 0,
        priority=payload.priority,
        due_date=payload.due_date,
        created_at=now,
        updated_at=now,
    )

    db.add(task)
    db.commit()
    db.refresh(task)
    return task

@app.put("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
        task_id: int = Path(ge=1, description="ID задачи для обновления"),
        payload: TaskUpdate = None,
        db: Session = Depends(get_db)
):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "задача не найдена")

    update_data = payload.dict(exclude_unset=True)

    if update_data:
        if "title" in update_data and update_data["title"] is not None:
            task.title = update_data["title"]

        if "details" in update_data:
            task.details = update_data["details"]

        if "is_done" in update_data and update_data["is_done"] is not None:
            task.is_done = 1 if update_data["is_done"] else 0

        if "priority" in update_data and update_data["priority"] is not None:
            task.priority = update_data["priority"]

        if "due_date" in update_data:
            task.due_date = update_data["due_date"]

        task.updated_at = datetime.datetime.now().isoformat()
        db.commit()
        db.refresh(task)

    return task

@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
        task_id: int = Path(ge=1, description="ID задачи для удаления"),
        db: Session = Depends(get_db)
):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "задача не найдена")

    db.delete(task)
    db.commit()