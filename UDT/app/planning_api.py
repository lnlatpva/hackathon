"""Подключение расширенного ядра к существующему FastAPI и PostgreSQL.

Старые модели и расчёты не изменяются. Расширенные расчёты хранятся отдельно,
поскольку их контракт включает материалы, логистику и заказы, которых не было в старом графе.
"""

import hashlib
import json
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy import DateTime, ForeignKey, Integer, String, select, update
from sqlalchemy.orm import Mapped, mapped_column
from pydantic import BaseModel, ConfigDict, Field
from udt_calc.planning import PlanRequest, CompareRequest, analyze_plan, compare_plans
from .db import Base, Json, uid, now

class PlanningRun(Base):
    """Неизменяемый снимок модели, сценария и результата для воспроизводимости."""
    __tablename__ = 'planning_runs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(200), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    input_snapshot: Mapped[dict] = mapped_column(Json, nullable=False)
    result_snapshot: Mapped[dict] = mapped_column(Json, nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, nullable=False)

class PlanningProject(Base):
    """Рабочая расширенная модель. Снимки выполненных расчётов остаются неизменными."""
    __tablename__ = 'planning_projects'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    request: Mapped[dict] = mapped_column(Json, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, nullable=False)

class ProjectInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request: PlanRequest
    expected_revision: int | None = Field(default=None, ge=1)

class DeleteProject(BaseModel):
    confirm_name: str

def register_planning_routes(app, DB, WHO, save):
    """Используем существующие зависимости авторизации и сессии БД, не дублируем их."""
    # Черновики планирования имеют собственный контракт; старые графы остаются доступны.
    def require_editor(user):
        if user.role not in ('administrator', 'technologist'):
            raise HTTPException(403, 'Изменять модели могут администратор и технолог')

    def project_out(row, full=True):
        data = {'id': row.id, 'name': row.name, 'revision': row.revision,
                'updated_at': row.updated_at}
        if full:
            data['request'] = row.request
        return data

    def get_project(db, project_id):
        row = db.get(PlanningProject, project_id)
        if row is None:
            raise HTTPException(404, 'Модель планирования не найдена')
        return row

    @app.get('/api/planning/projects', tags=['Модели планирования'])
    def projects(db: DB, user: WHO):
        rows = db.scalars(select(PlanningProject).order_by(PlanningProject.updated_at.desc())).all()
        return [project_out(row, full=False) for row in rows]

    @app.post('/api/planning/projects', status_code=201, tags=['Модели планирования'])
    def create_project(body: ProjectInput, db: DB, user: WHO):
        require_editor(user)
        project_id = uid()
        request = body.request.model_dump(mode='json')
        # Один стабильный идентификатор связывает черновик с историей расчётов.
        request['model']['id'] = project_id
        row = PlanningProject(id=project_id, name=request['model']['name'], owner_id=user.id,
                              request=request, revision=1)
        db.add(row)
        save(db)
        return project_out(row)

    @app.get('/api/planning/projects/{project_id}', tags=['Модели планирования'])
    def read_project(project_id: str, db: DB, user: WHO):
        return project_out(get_project(db, project_id))

    @app.put('/api/planning/projects/{project_id}', tags=['Модели планирования'])
    def update_project(project_id: str, body: ProjectInput, db: DB, user: WHO):
        require_editor(user)
        get_project(db, project_id)
        request = body.request.model_dump(mode='json')
        request['model']['id'] = project_id
        # Атомарная проверка версии предотвращает перезапись чужих изменений.
        result = db.execute(update(PlanningProject).where(
            PlanningProject.id == project_id, PlanningProject.revision == body.expected_revision
        ).values(request=request, name=request['model']['name'],
                 revision=PlanningProject.revision + 1, updated_at=now()))
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(409, 'Модель изменена в другой вкладке. Сохраните копию или загрузите новую версию.')
        save(db)
        return project_out(get_project(db, project_id))

    @app.delete('/api/planning/projects/{project_id}', status_code=204, tags=['Модели планирования'])
    def delete_project(project_id: str, body: DeleteProject, db: DB, user: WHO):
        if user.role != 'administrator':
            raise HTTPException(403, 'Удалять модели может только администратор')
        row = get_project(db, project_id)
        if body.confirm_name != row.name:
            raise HTTPException(422, 'Введите точное название модели')
        # История расчётов намеренно не удаляется вместе с рабочей моделью.
        db.delete(row)
        save(db)

    def run_out(row, full=True):
        data = {'id': row.id, 'model_name': row.model_name, 'mode': row.mode,
                'created_at': row.created_at, 'input_hash': row.input_hash,
                'model_id': row.input_snapshot.get('base', row.input_snapshot)['model']['id']}
        if full:
            data.update({'input_snapshot': row.input_snapshot, 'result': row.result_snapshot})
        return data

    def persist(db, user, request, mode):
        if user.role == 'observer':
            raise HTTPException(403, 'Наблюдатель имеет доступ только для чтения')
        # Сначала рассчитываем результат. Некорректный запрос не создаёт запись в истории.
        try:
            if mode == 'compare':
                result = compare_plans(request)
                name = request.base.model.name
            else:
                result = analyze_plan(request)
                name = request.model.name
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        snapshot = request.model_dump(mode='json')
        canonical = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        row = PlanningRun(owner_id=user.id, model_name=name, mode=mode,
                          input_snapshot=snapshot, result_snapshot=result,
                          input_hash=hashlib.sha256(canonical.encode('utf-8')).hexdigest())
        db.add(row)
        save(db)
        return run_out(row)

    @app.post('/api/planning/analyze', status_code=201, tags=['Расширенное планирование'])
    def analyze(request: PlanRequest, db: DB, user: WHO):
        """Планирование выпуска, ограничений, материалов и затрат за период."""
        return persist(db, user, request, 'analyze')

    @app.post('/api/planning/compare', status_code=201, tags=['Расширенное планирование'])
    def compare(request: CompareRequest, db: DB, user: WHO):
        """Сравнение базовой модели и изменений без перезаписи базы."""
        return persist(db, user, request, 'compare')

    @app.get('/api/planning/runs', tags=['Расширенное планирование'])
    def history(db: DB, user: WHO):
        """Последние 100 расчётов текущей организации без тяжёлых JSON-снимков."""
        rows = db.scalars(select(PlanningRun).order_by(PlanningRun.created_at.desc()).limit(100)).all()
        return [run_out(row, full=False) for row in rows]

    @app.get('/api/planning/runs/{run_id}', tags=['Расширенное планирование'])
    def read(run_id: str, db: DB, user: WHO):
        row = db.get(PlanningRun, run_id)
        if row is None:
            raise HTTPException(404, 'Расчёт не найден')
        return run_out(row)
