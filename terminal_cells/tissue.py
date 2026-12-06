"""Bounded tissue immune vignettes, deliberately compressed for illustration.

Resident B/plasma and mast cells remain in tissue. NK cells recognize only the
explicit abnormal human target, never a bacteriophage-infected microbe.
"""

from dataclasses import dataclass, field
import math
import random

from .catalog import MICROBES
from .models import Bacterium, State, microbe_axes, bacterial_scale


@dataclass
class Resident:
    id: int
    kind: str
    x: float
    y: float
    radius: float
    phase: str
    age: float = 0.0
    antigen: str | None = None
    next_at: float = 8.0


@dataclass
class Antibody:
    x: float
    y: float
    antigen: str
    vx: float
    vy: float
    age: float = 0.0


@dataclass
class Tissue:
    seed: int
    width: float
    height: float
    actors: list[Resident] = field(default_factory=list)
    antibodies: list[Antibody] = field(default_factory=list)
    signal_age: float = 100.0
    secreted: int = 0
    bound: int = 0
    releases: int = 0
    kills: int = 0
    fragments: int = 0
    rng: random.Random = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        self.rng = random.Random(self.seed ^ 0xBCE11)
        self._populate()

    @property
    def room(self):
        return self.width >= 100 and self.height >= 64

    def _populate(self):
        self.actors = (
            [
                Resident(-1, "bcell", self.width * 0.18, self.height * 0.25, 5, "resting"),
                Resident(
                    -2, "mast", self.width * 0.82, self.height * 0.75, 6, "loaded", next_at=35
                ),
                Resident(-3, "nk", self.width * 0.48, self.height * 0.25, 5.5, "patrolling"),
                Resident(-4, "abnormal", self.width * 0.78, self.height * 0.25, 7, "abnormal"),
            ]
            if self.room
            else []
        )

    @property
    def caption(self):
        if not self.room:
            return "Tissue detail needs at least 100 columns and 32 rows"
        return f"Tissue / antibodies bound {self.bound} / mast releases {self.releases} / NK contacts {self.kills}"

    def resize(self, width, height):
        was_room = self.room
        sx, sy = width / self.width, height / self.height
        self.width, self.height = width, height
        if not self.room:
            self.actors.clear()
            self.antibodies.clear()
            self.signal_age = 100
        elif not was_room:
            self._populate()
        else:
            for obj in [*self.actors, *self.antibodies]:
                obj.x *= sx
                obj.y *= sy

    def obstacles(self, x, y, padding=0, exempt=None):
        for actor in self.actors:
            if actor.id == exempt or actor.phase == "absent":
                continue
            dx, dy = x - actor.x, y - actor.y
            distance = math.hypot(dx, dy)
            overlap = actor.radius + padding - distance
            if overlap > 0:
                angle = math.atan2(dy, dx)
                yield math.cos(angle), math.sin(angle), overlap

    def attraction(self, cell):
        mast = next((a for a in self.actors if a.kind == "mast"), None)
        if mast is None or self.signal_age >= 24 or cell.state in (State.ENCLOSE, State.DIVIDE):
            return 0, 0
        dx, dy = mast.x - cell.x, mast.y - cell.y
        distance = math.hypot(dx, dy)
        if distance < mast.radius + cell.radius + 3 or distance > 75:
            return 0, 0
        strength = 1.4 * (1 - self.signal_age / 24)
        return dx / distance * strength, dy / distance * strength

    def _move(self, world, actor, tx, ty, dt, speed=1.8):
        dx, dy = tx - actor.x, ty - actor.y
        distance = math.hypot(dx, dy)
        if distance == 0:
            return
        angle = math.atan2(dy, dx)
        step = min(distance, dt * speed)
        for turn in (0, 0.5, -0.5, 1, -1):
            x = actor.x + math.cos(angle + turn) * step
            y = actor.y + math.sin(angle + turn) * step
            if not world.is_blocked(x, y, actor.radius, actor.id):
                actor.x, actor.y = x, y
                return

    def _bcell(self, world, actor, dt):
        if actor.phase == "resting" and world.time >= actor.next_at:
            eligible = [
                b
                for b in world.bacteria.values()
                if MICROBES[b.kind].bacterial
                and b.owner is None
                and b.entry is None
                and b.infection is None
                and math.hypot(b.x - actor.x, b.y - actor.y) < 50
            ]
            if eligible:
                actor.antigen = min(
                    eligible, key=lambda b: math.hypot(b.x - actor.x, b.y - actor.y)
                ).kind
                actor.phase, actor.age = "activating", 0
        elif actor.phase == "activating":
            actor.radius = 5 + min(1, actor.age / 20) * 2
            if actor.age >= 20:
                actor.phase, actor.age, actor.next_at = "plasma", 0, world.time
        elif actor.phase == "plasma" and world.time >= actor.next_at:
            actor.next_at = world.time + 3
            if len(self.antibodies) < 12:
                angle = self.rng.uniform(0, math.tau)
                self.antibodies.append(
                    Antibody(
                        actor.x + math.cos(angle) * (actor.radius + 1.8),
                        actor.y + math.sin(angle) * (actor.radius + 1.8),
                        actor.antigen,
                        math.cos(angle) * 0.4,
                        math.sin(angle) * 0.4,
                    )
                )
                self.secreted += 1

    def _mast(self, world, actor):
        if actor.phase == "loaded" and world.time >= actor.next_at:
            actor.phase, actor.age, self.signal_age = "releasing", 0, 0
            self.releases += 1
        elif actor.phase == "releasing" and actor.age >= 12:
            actor.phase, actor.age = "recovering", 0
        elif actor.phase == "recovering" and actor.age >= 60:
            actor.phase, actor.age = "loaded", 0
            actor.next_at = world.time + self.rng.uniform(45, 80)

    def _nk(self, world, actor, dt):
        target = next((a for a in self.actors if a.kind == "abnormal"), None)
        if target is None or target.phase not in ("abnormal", "contact"):
            if actor.phase == "contact":
                actor.phase, actor.age = "detaching", 0
            if actor.phase == "detaching":
                self._move(
                    world, actor, target.x - 28 if target else self.width / 2, actor.y + 2, dt
                )
                if actor.age >= 8:
                    actor.phase, actor.age = "patrolling", 0
            return
        if actor.phase in ("patrolling", "approaching"):
            actor.phase = "approaching"
            separation = actor.radius + target.radius + 1
            distance = math.hypot(actor.x - target.x, actor.y - target.y)
            if distance <= separation + 0.3:
                actor.phase, actor.age = "contact", 0
                target.phase = "contact"
            else:
                angle = math.atan2(actor.y - target.y, actor.x - target.x)
                self._move(
                    world,
                    actor,
                    target.x + math.cos(angle) * separation,
                    target.y + math.sin(angle) * separation,
                    dt,
                )
        elif actor.phase == "contact" and actor.age >= 8:
            target.phase, target.age = "shrinking", 0
            actor.phase, actor.age = "detaching", 0
            self.kills += 1

    def _target(self, world, actor, dt):
        if actor.phase == "shrinking":
            actor.radius = 7 - min(1, actor.age / 12) * 3
            if actor.age >= 12:
                actor.phase, actor.age = "blebbing", 0
        elif actor.phase == "blebbing" and actor.age >= 10:
            if len(world.bacteria) + 4 > world._limits()[1] * 2:
                return  # A recent resize can temporarily occupy the reserved slots.
            # Use the existing membrane/cup/vesicle lifecycle for clearance.
            # Yeast's non-bacterial catalog traits prevent phage/complement hits;
            # the explicit apoptotic flag supplies anatomy and disables growth.
            for i in range(4):
                angle = i * math.tau / 4
                obj = Bacterium(
                    world.next_id,
                    actor.x + math.cos(angle) * 5,
                    actor.y + math.sin(angle) * 5,
                    angle,
                    0,
                    "yeast",
                    math.inf,
                    math.inf,
                    apoptotic=True,
                )
                world.next_id += 1
                world.bacteria[obj.id] = obj
                self.fragments += 1
            actor.phase, actor.age = "absent", 0
        elif actor.phase == "absent" and actor.age >= 130:
            actor.phase, actor.age, actor.radius = "arriving", 0, 7
            actor.x, actor.y = self.width + 10, self.height * 0.25
        elif actor.phase == "arriving":
            # A replacement walks in; it never materializes in the field.
            self._move(world, actor, self.width * 0.78, self.height * 0.25, dt, 1.2)
            if abs(actor.x - self.width * 0.78) < 0.5:
                actor.phase, actor.age = "abnormal", 0

    def update(self, world, dt):
        if not self.room:
            return
        self.signal_age += dt
        target = next((a for a in self.actors if a.kind == "abnormal"), None)
        killer = next((a for a in self.actors if a.kind == "nk"), None)
        if (
            target is not None
            and target.phase == "contact"
            and (killer is None or killer.phase != "contact")
        ):
            target.phase, target.age = "abnormal", 0
        for obj in list(world.bacteria.values()):
            obj.antibody = max(0, obj.antibody - dt / 40)
            if obj.apoptotic:
                obj.apoptotic_age += dt
                if obj.apoptotic_age > 120 and obj.owner is None:
                    del world.bacteria[obj.id]  # Uncollected bodies gradually disintegrate.
        for actor in self.actors:
            actor.age += dt
            if actor.kind == "bcell":
                self._bcell(world, actor, dt)
            elif actor.kind == "mast":
                self._mast(world, actor)
            elif actor.kind == "nk":
                self._nk(world, actor, dt)
            else:
                self._target(world, actor, dt)
        for antibody in self.antibodies:
            antibody.age += dt
            vx, vy = world.current(antibody.x, antibody.y)
            antibody.x += (vx + antibody.vx) * dt
            antibody.y += (vy + antibody.vy) * dt
            # No homing: matching requires a genuine membrane encounter.
            for obj in world.bacteria.values():
                if obj.owner is not None or obj.entry is not None:
                    continue
                dx, dy = antibody.x - obj.x, antibody.y - obj.y
                a, b = microbe_axes(obj)
                scale = bacterial_scale(obj)
                ca, sa = math.cos(obj.angle), math.sin(obj.angle)
                contact = ((dx * ca + dy * sa) / (a * scale + 0.8)) ** 2 + (
                    (-dx * sa + dy * ca) / (b * scale + 0.8)
                ) ** 2 <= 1
                if contact:
                    if obj.kind == antibody.antigen and obj.infection is None and not obj.apoptotic:
                        obj.antibody = 1
                        antibody.age = 100
                        self.bound += 1
                    else:
                        angle = math.atan2(dy, dx)
                        antibody.x = obj.x + math.cos(angle) * (max(a, b) * scale + 1)
                        antibody.y = obj.y + math.sin(angle) * (max(a, b) * scale + 1)
                        antibody.vx, antibody.vy = -antibody.vx, -antibody.vy
                    break
            world._exclude(antibody, 0.6)
        self.antibodies = [
            a
            for a in self.antibodies
            if a.age < 30 and 0 <= a.x <= self.width and 0 <= a.y <= self.height
        ]
