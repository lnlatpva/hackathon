"""Контракты универсального планирования за один период.

Модель не содержит названий деталей, работников или операций конкретной фабрики.
Все числовые величины имеют фиксированную единицу, указанную в имени/описании поля.
Ноль — явное значение. Неизвестные стоимости и времена ВПП остаются None.
"""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, allow_inf_nan=False)

class Entity(Contract):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=500)

class Item(Entity):
    unit: str = Field(min_length=1)  # Например, шт., кг, литр.
    # Цена расходуемого внешнего материала; для полуфабриката, уже учтённого в затратах, задают 0.
    consumption_cost: float | None = Field(default=None, ge=0)
    inventory_value: float | None = Field(default=None, ge=0)
    include_in_wip: bool = True  # Методика предприятия может исключать отдельные позиции.

class Location(Entity):
    x_m: float | None = None
    y_m: float | None = None

class Flow(Contract):
    item_id: str
    quantity: float = Field(gt=0)  # На один цикл операции или одну единицу транспортного комплекта.

class Stock(Entity):
    location_id: str
    item_id: str
    initial: float = Field(ge=0)
    supply: float = Field(ge=0)  # Внешнее поступление в рассматриваемом периоде.
    reserve: float = Field(default=0, ge=0)  # Обязательный остаток на конец периода.
    end_capacity: float | None = Field(default=None, ge=0)

    @model_validator(mode='after')
    def check_capacity(self):
        if self.end_capacity is not None and self.reserve > self.end_capacity:
            raise ValueError('Обязательный остаток превышает вместимость на конец периода')
        return self

class Resource(Entity):
    kind: Literal['labor', 'equipment', 'vehicle', 'tool', 'other']
    quantity: int = Field(ge=0, le=10000)
    downtime_seconds_per_unit: float = Field(default=0, ge=0)
    cost_per_unit_per_period: float | None = Field(default=None, ge=0)

class Work(Contract):
    resource_id: str
    seconds: float = Field(gt=0)  # Суммарная занятость ресурса на один цикл.

class Step(Entity):
    seconds: float = Field(ge=0)
    value_adding: bool | None = None

class Operation(Entity):
    location_id: str
    inputs: tuple[Flow, ...] = ()
    outputs: tuple[Flow, ...] = Field(min_length=1)
    # Цикл можно задать одним числом или последовательностью элементов.
    cycle_seconds: float | None = Field(default=None, gt=0)
    steps: tuple[Step, ...] = ()
    setup_seconds: float = Field(default=0, ge=0)  # Переналадка на каждый цикл.
    downtime_seconds: float = Field(default=0, ge=0)  # Недоступное время одного канала за период.
    channels: int = Field(default=1, ge=1, le=10000)
    yield_rate: float = Field(default=1, ge=0, le=1)  # Ожидаемая доля годного выхода, не случайная симуляция.
    work: tuple[Work, ...] = ()
    cost_per_cycle: float | None = Field(default=None, ge=0)

    @property
    def duration(self):
        return (self.cycle_seconds if self.cycle_seconds is not None else sum(s.seconds for s in self.steps)) + self.setup_seconds

    @model_validator(mode='after')
    def check_cycle(self):
        if (self.cycle_seconds is None) == (not self.steps):
            raise ValueError('Укажите ровно один способ задания цикла: cycle_seconds или steps')
        if self.duration <= 0:
            raise ValueError('Длительность цикла должна быть положительной')
        return self

class Route(Entity):
    from_location_id: str
    to_location_id: str
    loads: tuple[Flow, ...] = Field(min_length=1)
    batch_size: int = Field(gt=0, le=10000)
    full_batch: bool = True
    # Время одного рейса включает возврат, если он необходим для повторного рейса.
    trip_seconds: float | None = Field(default=None, gt=0)
    distance_m: float | None = Field(default=None, ge=0)
    speed_mps: float | None = Field(default=None, gt=0)
    handling_seconds: float | None = Field(default=None, ge=0)
    return_distance_m: float | None = Field(default=None, ge=0)
    return_speed_mps: float | None = Field(default=None, gt=0)
    resource_ids: tuple[str, ...] = ()
    channels: int = Field(default=1, ge=1, le=10000)
    cost_per_trip: float | None = Field(default=None, ge=0)

    @property
    def duration(self):
        if self.trip_seconds is not None:
            return self.trip_seconds
        return self.distance_m / self.speed_mps + self.handling_seconds + (self.return_distance_m / self.return_speed_mps if self.return_distance_m else 0)

    @model_validator(mode='after')
    def check_route(self):
        if self.from_location_id == self.to_location_id:
            raise ValueError('Начало и конец маршрута должны различаться')
        if self.trip_seconds is None:
            if any(x is None for x in (self.distance_m, self.speed_mps, self.handling_seconds, self.return_distance_m)):
                raise ValueError('Нужно время рейса либо все параметры движения, обработки и возврата')
            if self.return_distance_m and self.return_speed_mps is None:
                raise ValueError('Не указана скорость возврата')
        if self.duration <= 0:
            raise ValueError('Время рейса должно быть положительным')
        return self

class Order(Entity):
    item_id: str
    location_id: str
    demand: float = Field(ge=0)
    price: float | None = Field(default=None, ge=0)
    priority: float = Field(default=1, gt=0)

class Precedence(Contract):
    before_id: str
    after_id: str
    transit_seconds: float | None = Field(default=None, ge=0)
    waiting_seconds: float | None = Field(default=None, ge=0)

class CostRule(Entity):
    """Дополнительная статья затрат; базовые тарифы не должны её дублировать."""
    basis: Literal['external_quantity', 'resource_hour', 'distance_m', 'accepted_unit']
    target_id: str | None = None
    rate: float = Field(ge=0)
    quantity: float | None = Field(default=None, ge=0)  # Например, известное число нарушений или арендуемых площадей.

class PlanModel(Entity):
    period_seconds: float = Field(gt=0, le=1e9)
    currency: str = Field(default='RUB', pattern=r'^[A-Z]{3}$')
    fixed_cost: float | None = Field(default=None, ge=0)
    cost_rules: tuple[CostRule, ...] = Field(default=(), max_length=300)
    wip_location_ids: tuple[str, ...] | None = None  # Явная область учёта НЗП.
    items: tuple[Item, ...] = Field(min_length=1, max_length=500)
    locations: tuple[Location, ...] = Field(min_length=1, max_length=200)
    stocks: tuple[Stock, ...] = Field(default=(), max_length=1000)
    resources: tuple[Resource, ...] = Field(default=(), max_length=300)
    operations: tuple[Operation, ...] = Field(min_length=1, max_length=300)
    routes: tuple[Route, ...] = Field(default=(), max_length=300)
    orders: tuple[Order, ...] = Field(min_length=1, max_length=100)
    precedence: tuple[Precedence, ...] = Field(default=(), max_length=1000)
    target_operation_id: str | None = None
    # При отсутствии сведений о независимости параллельных операций ВПП остаётся оценкой снизу.
    assume_independent_resources: bool = False
    inventory_complete: bool = False  # True: незаданные позиции действительно имеют нулевой внешний запас.
    precedence_complete: bool = False  # True: все предшествования для цели явно заданы.
    source_kind: Literal['measured', 'normative', 'synthetic', 'mixed']

class PlanRequest(Contract):
    model: PlanModel
    objective: Literal['max_output', 'max_profit'] = 'max_output'
    integer_batches: bool = True

class Change(Contract):
    action: Literal['add', 'update', 'remove']
    entity: Literal['items', 'locations', 'stocks', 'resources', 'operations', 'routes', 'orders', 'cost_rules', 'model']
    entity_id: str
    values: dict = Field(default_factory=dict)
    reason: str = Field(min_length=1, max_length=500)

class CompareRequest(Contract):
    base: PlanRequest
    changes: tuple[Change, ...] = Field(min_length=1, max_length=100)
