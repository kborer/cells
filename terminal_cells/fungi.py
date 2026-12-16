"""Bounded fungal ecology; time is accelerated, organisms are illustrative.

Compartments correspond to edges (keyed by their distal node). Graph edits
compact storage and invalidate microbial rails together, never leaving stale
indices in the simulation or picking layer.
"""

import math
from dataclasses import replace

from .models import State, clamp


OLD_AGE = 180.0
STARVATION = 65.0
DECAY_TIME = 16.0


def sync(hypha):
    """Support hand-built fixtures as well as compartments added by growth."""
    hypha.ages.extend([0.0] * (len(hypha.nodes) - len(hypha.ages)))
    hypha.hunger.extend([0.0] * (len(hypha.nodes) - len(hypha.hunger)))


def nearest(hypha, x, y):
    best = None
    for a, b in hypha.edges:
        if b in hypha.decay:
            continue
        ax, ay = hypha.nodes[a]
        bx, by = hypha.nodes[b]
        dx, dy = bx - ax, by - ay
        t = clamp(((x - ax) * dx + (y - ay) * dy) / max(0.001, dx * dx + dy * dy), 0, 1)
        px, py = ax + dx * t, ay + dy * t
        distance = math.hypot(x - px, y - py)
        if best is None or distance < best[0]:
            best = distance, b, px, py
    return best


def immune_target(world, cell):
    """Long hyphae invite local extracellular attack, not whole-network uptake."""
    if cell.kind != "neutrophil" or cell.state is not State.WANDER or cell.cooldown:
        return None
    best = None
    for hypha in world.hyphae:
        hit = nearest(hypha, cell.x, cell.y)
        recognition = 10 if hit and hypha.damage.get(hit[1], 0) > 0.15 else 0
        if (
            hit
            and hit[0] < cell.radius + 20 + recognition
            and (best is None or hit[0] < best[1][0])
        ):
            best = hypha, hit
    return best


def immune_motion(world, cell, target, dt):
    hypha, (distance, node, x, y) = target
    cell.heading = cell.reach_angle = math.atan2(y - cell.y, x - cell.x)
    surface = cell.outline(cell.heading, world.time)
    if distance > surface + 1.8:
        cell.reach = min(2.0, max(0, 5 - (distance - surface)))
        return math.cos(cell.heading) * 2.6, math.sin(cell.heading) * 2.6
    # Sustained contact damages only this compartment. A local pulse is drawn
    # by all styles; the rest of the fungus retains its normal identity color.
    cell.reach = 1.5
    hypha.damage[node] = min(1.0, hypha.damage.get(node, 0) + dt / 9)
    if hypha.damage[node] >= 1:
        hypha.decay.setdefault(node, 0.0)
        cell.cooldown = 12
    # Counter local fluid flow while holding contact; other-cell avoidance and
    # the common membrane solver still take precedence.
    vx, vy = world._cell_current(cell)
    return -vx, -vy


def bacterial_contact(world, microbe, dt):
    """A subset of rods stands in for antagonistic Pseudomonas-like strains."""
    if microbe.kind != "rod" or microbe.id % 4 or microbe.rail is None:
        return False
    if microbe.rail >= len(world.hyphae) or world.time >= microbe.rail_until:
        return False
    hypha = world.hyphae[microbe.rail]
    edge = (microbe.rail_from, microbe.rail_to)
    edge = edge if edge in hypha.edges else edge[::-1]
    if edge not in hypha.edges or edge[1] in hypha.decay:
        return False
    hit = nearest(hypha, microbe.x, microbe.y)
    if hit is None or hit[0] > 2.8:
        return False
    node = hit[1]
    hypha.damage[node] = min(1.0, hypha.damage.get(node, 0) + dt / 30)
    microbe.fed_until = world.time + 1
    if hypha.damage[node] >= 1:
        hypha.decay.setdefault(node, 0.0)
        microbe.rail = None
        microbe.rail_ready = world.time + 8
    else:
        # Attachment lasts long enough to be visible but remains escapable.
        microbe.rail_until = max(microbe.rail_until, world.time + 2)
    return True


def remove_segments(world, hypha, nodes):
    """Retire compartments, reclaim capacity, and atomically detach riders."""
    hypha.edges = [(a, b) for a, b in hypha.edges if b not in nodes]
    hypha.tips = [(n, h) for n, h in hypha.tips if n not in nodes]
    used = {n for edge in hypha.edges for n in edge}
    hypha.tips = [(n, h) for n, h in hypha.tips if n in used]
    order = sorted(used)
    mapping = {old: new for new, old in enumerate(order)}
    sync(hypha)
    hypha.nodes = [hypha.nodes[i] for i in order]
    hypha.ages = [hypha.ages[i] for i in order]
    hypha.hunger = [hypha.hunger[i] for i in order]
    hypha.edges = [(mapping[a], mapping[b]) for a, b in hypha.edges]
    hypha.tips = [(mapping[n], h) for n, h in hypha.tips]
    hypha.damage = {
        mapping[n]: v for n, v in hypha.damage.items() if n in mapping and n not in nodes
    }
    hypha.decay = {mapping[n]: v for n, v in hypha.decay.items() if n in mapping and n not in nodes}
    for microbe in world.bacteria.values():
        microbe.rail = None
        microbe.fungal_feeding = False
        microbe.rail_ready = max(microbe.rail_ready, world.time + 1)
    if not hypha.edges:
        world.hyphae = [h for h in world.hyphae if h is not hypha]
    else:
        # Existing mouse/keyboard selections hold object identities and edge
        # indices. Retire their identity so a remapped edge cannot be mistaken
        # for the previously selected compartment.
        world.hyphae = [replace(h) if h is hypha else h for h in world.hyphae]


def update(world, dt):
    for hypha in list(world.hyphae):
        sync(hypha)
        for i in range(len(hypha.nodes)):
            hypha.ages[i] += dt
            hypha.hunger[i] += dt
        # Nutrient uptake by growing tips sustains connected compartments.
        # Severed components cannot receive food through a missing segment.
        fed = set()
        for tip, _ in hypha.tips:
            if tip in hypha.decay:
                continue
            x, y = hypha.nodes[tip]
            for patch in world.nutrients:
                if patch.amount > 0.2 and math.hypot(x - patch.x, y - patch.y) < patch.radius:
                    patch.amount = max(0.1, patch.amount - dt * 0.08)
                    fed.add(tip)
                    break
        if fed:
            links = {i: [] for i in range(len(hypha.nodes))}
            for a, b in hypha.edges:
                if b not in hypha.decay:
                    links[a].append(b)
                    links[b].append(a)
            queue = list(fed)
            while queue:
                node = queue.pop()
                for neighbor in links[node]:
                    if neighbor not in fed:
                        fed.add(neighbor)
                        queue.append(neighbor)
            for node in fed:
                hypha.hunger[node] = 0
        retired = set()
        for a, b in hypha.edges:
            if hypha.damage.get(b, 0) >= 1 or (
                hypha.ages[b] > OLD_AGE and hypha.hunger[b] > STARVATION
            ):
                hypha.decay.setdefault(b, 0.0)
            if b in hypha.decay:
                hypha.decay[b] += dt
                if hypha.decay[b] >= DECAY_TIME:
                    x, y = hypha.nodes[b]
                    world._add_nutrient(x, y, 0.6)
                    retired.add(b)
            elif b in hypha.damage:
                hypha.damage[b] = max(0, hypha.damage[b] - dt / 180)
        if retired:
            remove_segments(world, hypha, retired)
        elif not hypha.edges and hypha.ages and hypha.ages[0] > OLD_AGE:
            remove_segments(world, hypha, {0})
