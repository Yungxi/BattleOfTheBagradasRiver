"""
Battle of Bagradas River (255 BC) - A Pygame Battle Simulator
Player commands Carthaginian forces against Roman legions.
"""

import pygame
import random
import math
import sys
import os
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and PyInstaller"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


# Initialize Pygame
pygame.init()

# Constants
SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 800
FPS = 60

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (180, 50, 50)
DARK_RED = (120, 30, 30)
BLUE = (50, 50, 180)
DARK_BLUE = (30, 30, 120)
GREEN = (50, 150, 50)
BROWN = (139, 90, 43)
GRAY = (128, 128, 128)
DARK_GRAY = (64, 64, 64)
YELLOW = (255, 215, 0)
SAND = (194, 178, 128)
LIGHT_BROWN = (181, 137, 89)
DARK_BROWN = (101, 67, 33)
PURPLE = (128, 0, 128)
ORANGE = (255, 140, 0)

class GameState(Enum):
    MENU = 1
    TERRAIN_SELECT = 2
    FORMATION_SELECT = 3
    BATTLE = 4
    VICTORY = 5
    DEFEAT = 6

class UnitType(Enum):
    # Carthaginian units
    CARTHAGE_INFANTRY = 1
    CARTHAGE_CAVALRY = 2
    WAR_ELEPHANT = 3
    # Roman units
    ROMAN_VELITES = 4
    ROMAN_HASTATI = 5
    ROMAN_PRINCIPES = 6
    ROMAN_TRIARII = 7
    ROMAN_CAVALRY = 8

class Terrain(Enum):
    PLAINS = 1
    ROCKY_HILLS = 2

@dataclass
class UnitStats:
    """Base stats for unit types"""
    max_health: int
    attack: int
    defense: int
    speed: float
    morale: int
    size: int  # Visual size

# Unit base stats
UNIT_STATS = {
    UnitType.CARTHAGE_INFANTRY: UnitStats(100, 12, 10, 1.5, 60, 8),
    UnitType.CARTHAGE_CAVALRY: UnitStats(80, 18, 6, 3.7, 60, 10),
    UnitType.WAR_ELEPHANT: UnitStats(300, 35, 15, 1.0, 60, 20),
    UnitType.ROMAN_VELITES: UnitStats(60, 8, 4, 2.5, 90, 6),
    UnitType.ROMAN_HASTATI: UnitStats(90, 14, 12, 1.4, 90, 8),
    UnitType.ROMAN_PRINCIPES: UnitStats(110, 16, 14, 1.3, 90, 8),
    UnitType.ROMAN_TRIARII: UnitStats(130, 18, 16, 1.2, 90, 9),
    UnitType.ROMAN_CAVALRY: UnitStats(75, 15, 5, 3, 90, 10),
}

# Terrain modifiers: (attack_mult, defense_mult, speed_mult)
TERRAIN_MODIFIERS = {
    Terrain.PLAINS: {
        UnitType.CARTHAGE_INFANTRY: (1.0, 1.0, 1.0),
        UnitType.CARTHAGE_CAVALRY: (1.2, 1.0, 1.2),
        UnitType.WAR_ELEPHANT: (1.3, 1.0, 1.1),
        UnitType.ROMAN_VELITES: (1.0, 1.0, 1.0),
        UnitType.ROMAN_HASTATI: (1.0, 1.0, 1.0),
        UnitType.ROMAN_PRINCIPES: (1.0, 1.0, 1.0),
        UnitType.ROMAN_TRIARII: (1.0, 1.0, 1.0),
        UnitType.ROMAN_CAVALRY: (1.2, 1.0, 1.2),
    },
    Terrain.ROCKY_HILLS: {
        UnitType.CARTHAGE_INFANTRY: (1.0, 1.3, 0.85),
        UnitType.CARTHAGE_CAVALRY: (0.3, 0.4, 0.3),      # Extremely ineffective
        UnitType.WAR_ELEPHANT: (0.2, 0.3, 0.2),          # Extremely ineffective
        UnitType.ROMAN_VELITES: (1.2, 1.2, 1.0),
        UnitType.ROMAN_HASTATI: (1.1, 1.4, 0.9),
        UnitType.ROMAN_PRINCIPES: (1.1, 1.4, 0.9),
        UnitType.ROMAN_TRIARII: (1.2, 1.5, 0.85),
        UnitType.ROMAN_CAVALRY: (0.3, 0.4, 0.3),         # Extremely ineffective
    },
}

class Unit:
    """Individual unit on the battlefield"""

    def __init__(self, unit_type: UnitType, x: float, y: float, is_carthaginian: bool):
        self.unit_type = unit_type
        self.x = x
        self.y = y
        self.is_carthaginian = is_carthaginian

        stats = UNIT_STATS[unit_type]
        self.max_health = stats.max_health
        self.health = stats.max_health
        self.base_attack = stats.attack
        self.base_defense = stats.defense
        self.base_speed = stats.speed
        self.morale = stats.morale
        self.size = stats.size

        # Current modified stats
        self.attack = self.base_attack
        self.defense = self.base_defense
        self.speed = self.base_speed

        self.target: Optional['Unit'] = None
        self.attack_cooldown = 0
        self.is_alive = True
        self.is_routing = False
        self.route_timer = 0

        # Combat state
        self.in_combat = False
        self.damage_flash = 0
        self.has_surrendered = False  # Unit has given up and surrendered
        self.has_engaged = False  # Unit has attacked at least once (can't retreat until engaged)

        # Cavalry flanking state
        self.is_flanking = False
        self.flank_target_y = None  # Y position to flank toward
        self.flank_phase = 0  # 0=moving to flank, 1=circling behind, 2=attacking
        self.encirclement_bonus = 0  # Bonus from surrounding enemies
        self.is_flanking_attack = False  # True if attacking from flank/rear

        # Formation state
        self.initial_x = x  # Starting position for formation reference
        self.initial_y = y
        self.formation_cohesion = 1.0  # How well unit maintains formation (1.0 = perfect)
        self.advance_with_line = True  # Whether to advance with formation line
        self.formation_broken_by_elephant = False  # Track if elephant already broke this unit's formation

    def apply_terrain_modifiers(self, terrain: Terrain):
        """Apply terrain-based stat modifications"""
        mods = TERRAIN_MODIFIERS[terrain].get(self.unit_type, (1.0, 1.0, 1.0))
        self.attack = int(self.base_attack * mods[0])
        self.defense = int(self.base_defense * mods[1])
        self.speed = self.base_speed * mods[2]

    def distance_to(self, other: 'Unit') -> float:
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)

    def move_toward(self, target_x: float, target_y: float, dt: float):
        """Move toward a target position"""
        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.sqrt(dx*dx + dy*dy)

        if dist > 0:
            self.x += (dx / dist) * self.speed * 60 * dt
            self.y += (dy / dist) * self.speed * 60 * dt

    def is_cavalry(self) -> bool:
        """Check if this unit is cavalry"""
        return self.unit_type in [UnitType.CARTHAGE_CAVALRY, UnitType.ROMAN_CAVALRY]

    def is_infantry(self) -> bool:
        """Check if this unit is infantry (not cavalry or elephant)"""
        return self.unit_type in [
            UnitType.CARTHAGE_INFANTRY,
            UnitType.ROMAN_VELITES, UnitType.ROMAN_HASTATI,
            UnitType.ROMAN_PRINCIPES, UnitType.ROMAN_TRIARII
        ]

    def is_elephant(self) -> bool:
        """Check if this unit is a war elephant"""
        return self.unit_type == UnitType.WAR_ELEPHANT

    def get_formation_line_x(self, allies: List['Unit']) -> float:
        """Get the average X position of nearby allies in the same formation line"""
        if not allies:
            return self.x

        # Find allies at similar Y position (same horizontal line)
        line_allies = [a for a in allies if a.is_alive and not a.is_routing
                       and abs(a.y - self.y) < 60
                       and a.unit_type == self.unit_type]

        if not line_allies:
            return self.x

        return sum(a.x for a in line_allies) / len(line_allies)

    def get_formation_advance_x(self, allies: List['Unit'], is_carthaginian: bool) -> float:
        """Get the furthest forward X position of the formation line"""
        if not allies:
            return self.x

        # Get all infantry allies
        infantry_allies = [a for a in allies if a.is_alive and not a.is_routing
                          and a.is_infantry()]

        if not infantry_allies:
            return self.x

        if is_carthaginian:
            # Carthaginians advance right (toward higher X)
            return max(a.x for a in infantry_allies)
        else:
            # Romans advance left (toward lower X)
            return min(a.x for a in infantry_allies)

    def get_flank_position(self, enemy_center_y: float, enemy_front_x: float) -> Tuple[float, float]:
        """Calculate flanking position for cavalry"""
        # Determine which flank to go to based on current position
        if self.y < enemy_center_y:
            # Go to top flank
            flank_y = enemy_center_y - 250
        else:
            # Go to bottom flank
            flank_y = enemy_center_y + 250

        # Move behind enemy lines (past their front line)
        if self.is_carthaginian:
            flank_x = enemy_front_x + 150  # Get behind Romans (to their right)
        else:
            flank_x = enemy_front_x - 150  # Get behind Carthaginians (to their left)

        return flank_x, flank_y

    def calculate_attack_angle(self, target: 'Unit') -> float:
        """Calculate the angle of attack relative to enemy facing direction
        Returns a value from 0 (frontal) to 1 (rear)"""
        # Enemy infantry faces toward opponent's side
        # Romans face left (toward Carthaginians), Carthaginians face right

        if target.is_carthaginian:
            # Target is Carthaginian, they face right (+x direction)
            # Attacker from the right = frontal, from left = rear
            relative_x = self.x - target.x
            if relative_x > 0:
                return 0.0  # Frontal attack
            else:
                return min(1.0, abs(relative_x) / 100)  # Rear attack scales with distance behind
        else:
            # Target is Roman, they face left (-x direction)
            # Attacker from the left = frontal, from right = rear
            relative_x = self.x - target.x
            if relative_x < 0:
                return 0.0  # Frontal attack
            else:
                return min(1.0, relative_x / 100)  # Rear attack scales

    def calculate_flank_angle(self, target: 'Unit', enemy_center_y: float) -> float:
        """Calculate if attacking from the flank (side)
        Returns 0-1 where 1 is perfect flank"""
        # Check if attacker is far from the center line vertically
        dy = abs(self.y - enemy_center_y)

        # Flanking bonus if attacker is coming from the sides
        if (self.y < enemy_center_y and target.y > enemy_center_y - 50) or \
           (self.y > enemy_center_y and target.y < enemy_center_y + 50):
            return min(1.0, dy / 150)
        return 0.0

    def take_damage(self, damage: int):
        """Take damage and check for death/routing"""
        # Formation bonus applied via formation_cohesion
        effective_defense = self.defense
        if self.is_infantry() and self.advance_with_line:
            effective_defense = int(self.defense * (1.0 + self.formation_cohesion * 0.3))

        actual_damage = max(1, damage - effective_defense // 3)
        self.health -= actual_damage
        self.damage_flash = 10
        self.has_engaged = True  # Being attacked also counts as engagement

        # Morale check - formation provides morale support
        # Units must engage in combat at least once before they can retreat
        health_percent = self.health / self.max_health
        morale_threshold = self.morale
        if self.advance_with_line:
            morale_threshold = min(95, self.morale + 10)  # Better morale in formation

        # Only allow routing if unit has engaged (attacked at least once)
        if self.has_engaged and health_percent < 0.3 and random.random() > morale_threshold / 100:
            self.is_routing = True

        if self.health <= 0:
            self.is_alive = False

    def break_nearby_formations(self, enemies: List['Unit'], target: 'Unit', radius: float = 60):
        """Elephants smash through and break nearby enemy formations in a small circle around impact"""
        # Break formations only in a small circle around the TARGET (impact point), not around the elephant
        impact_x = target.x
        impact_y = target.y

        for enemy in enemies:
            if enemy.is_alive and not enemy.is_routing and not enemy.has_surrendered:
                # Only break formation if not already broken by elephant
                if not enemy.formation_broken_by_elephant:
                    # Distance from the IMPACT POINT (target), not from elephant
                    dx = enemy.x - impact_x
                    dy = enemy.y - impact_y
                    dist = math.sqrt(dx*dx + dy*dy)
                    if dist < radius:
                        # Break their formation (permanently for this battle)
                        enemy.advance_with_line = False
                        enemy.formation_cohesion = 0
                        enemy.formation_broken_by_elephant = True
                        # Chance to cause panic
                        if random.random() < 0.1:
                            enemy.morale -= 5

    def attack_target(self, target: 'Unit', enemy_center_y: float = None, enemies: List['Unit'] = None):
        """Attack the target unit"""
        if self.attack_cooldown <= 0:
            # Calculate damage with some randomness
            damage = self.attack + random.randint(-3, 5)

            # Elephants cause fear, extra damage, and BREAK FORMATIONS (once per enemy)
            if self.unit_type == UnitType.WAR_ELEPHANT:
                damage += random.randint(5, 15)
                # Chance to cause enemy to route from elephant fear
                if random.random() < 0.05:
                    target.morale -= 10
                # Break target's formation (only if not already broken by elephant)
                if not target.formation_broken_by_elephant:
                    target.advance_with_line = False
                    target.formation_cohesion = 0
                    target.formation_broken_by_elephant = True
                    # Also break formations in small circle around impact point
                    if enemies:
                        self.break_nearby_formations(enemies, target, radius=50)

            # Cavalry bonuses
            if self.is_cavalry():
                # Charge bonus if not already in combat
                if not self.in_combat:
                    damage = int(damage * 1.5)  # Charge bonus

                # Flanking/rear attack bonus
                rear_bonus = self.calculate_attack_angle(target)
                if rear_bonus > 0.3:
                    self.is_flanking_attack = True
                    damage = int(damage * (1.0 + rear_bonus * 0.8))  # Up to 80% bonus for rear
                    # Rear attacks cause morale damage
                    if random.random() < 0.15:
                        target.morale -= 5

                # Flank attack bonus (from sides)
                if enemy_center_y is not None:
                    flank_bonus = self.calculate_flank_angle(target, enemy_center_y)
                    if flank_bonus > 0.3:
                        self.is_flanking_attack = True
                        damage = int(damage * (1.0 + flank_bonus * 0.5))  # Up to 50% bonus

                # Encirclement bonus - extra damage when enemies surrounded
                if self.encirclement_bonus > 0:
                    damage = int(damage * (1.0 + self.encirclement_bonus * 0.3))
                    # Encircled units have morale penalty
                    if random.random() < 0.1:
                        target.morale -= 3

            target.take_damage(damage)
            self.attack_cooldown = 30  # Frames between attacks
            self.in_combat = True
            self.has_engaged = True  # Mark that this unit has fought

    def update(self, enemies: List['Unit'], allies: List['Unit'], dt: float,
                enemy_center: Tuple[float, float] = None, enemy_front_x: float = None,
                elephants_engaged: bool = False):
        """Update unit state"""
        if not self.is_alive:
            return

        # Update cooldowns
        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1
        if self.damage_flash > 0:
            self.damage_flash -= 1

        # Reset flanking attack flag
        self.is_flanking_attack = False

        # Routing behavior - units try to flee but can't leave battlefield
        if self.is_routing:
            self.route_timer += dt

            # Try to run away from battle
            direction = -1 if self.is_carthaginian else 1
            new_x = self.x + direction * self.speed * 80 * dt

            # Keep unit on battlefield (can't escape off edges)
            min_x = 50
            max_x = SCREEN_WIDTH - 50

            if new_x < min_x or new_x > max_x:
                # Hit edge of battlefield - surrender after a moment
                if self.route_timer > 2:
                    self.has_surrendered = True
                    self.is_routing = False  # Stop routing, now surrendered
            else:
                self.x = new_x

            # If routing for too long without escaping, surrender
            if self.route_timer > 5:
                self.has_surrendered = True
                self.is_routing = False
            return

        # Surrendered units don't act
        if self.has_surrendered:
            return

        # Get enemy center for flanking calculations
        enemy_center_x = enemy_center[0] if enemy_center else SCREEN_WIDTH // 2
        enemy_center_y = enemy_center[1] if enemy_center else SCREEN_HEIGHT // 2

        # Calculate encirclement bonus (how surrounded are nearby enemies)
        if self.is_cavalry() and enemies:
            self.calculate_encirclement(allies, enemy_center_x)

        # Cavalry flanking behavior - wait completely still until front lines engage
        if self.is_cavalry() and not self.in_combat and enemy_front_x is not None:
            # Only start flanking maneuvers after main force has engaged
            if elephants_engaged:
                self.update_cavalry_flanking(enemies, enemy_center_y, enemy_front_x, dt)
            # Cavalry stays completely still until front lines make contact
            return

        # Find nearest enemy distance (for formation break check)
        nearest_enemy_dist = float('inf')
        for enemy in enemies:
            if enemy.is_alive and not enemy.is_routing:
                dist = self.distance_to(enemy)
                if dist < nearest_enemy_dist:
                    nearest_enemy_dist = dist

        # INFANTRY FORMATION BEHAVIOR - stay in formation much longer
        if self.is_infantry() and self.advance_with_line:
            # Unit-specific formation break distances - much tighter now
            if self.unit_type == UnitType.ROMAN_VELITES:
                formation_break_distance = 60  # Skirmishers engage earlier but still hold
            elif self.unit_type == UnitType.ROMAN_TRIARII:
                formation_break_distance = 25  # Elite reserves hold formation until contact
            elif self.unit_type in [UnitType.ROMAN_PRINCIPES, UnitType.ROMAN_HASTATI]:
                formation_break_distance = 35  # Main line infantry holds tight
            else:
                formation_break_distance = 40  # Default - Carthaginian infantry

            if nearest_enemy_dist > formation_break_distance:
                # Maintain formation and advance together
                self.update_infantry_formation(allies, enemy_front_x, dt)
                return
            else:
                # Close to enemy - break formation and engage
                self.advance_with_line = False

        # ELEPHANT BEHAVIOR - advance steadily but don't scatter
        if self.is_elephant():
            if nearest_enemy_dist > 100:
                # Advance toward enemy but maintain rough position
                self.update_elephant_advance(allies, enemy_front_x, dt)
                return

        # Find best enemy target - prefer enemies at similar Y position to maintain spread
        if self.target is None or not self.target.is_alive:
            self.in_combat = False
            self.is_flanking = False
            self.flank_phase = 0

            # Cavalry prefers flank/rear targets
            if self.is_cavalry():
                self.target = self.find_flank_target(enemies, enemy_center_y)
            else:
                # Infantry/elephants prefer enemies near the center (creates huddle)
                self.target = self.find_best_target(enemies, enemy_center_y)

        # Find the center of active combat (where units are fighting)
        combat_center_x, combat_center_y = self.find_combat_center(allies, enemies)
        if combat_center_x is None:
            combat_center_x = SCREEN_WIDTH // 2  # Fall back to screen center
        if combat_center_y is None:
            combat_center_y = enemy_center_y

        # Move toward and attack target
        if self.target:
            dist = self.distance_to(self.target)
            engage_range = self.size + self.target.size + 5

            if dist > engage_range:
                self.move_toward(self.target.x, self.target.y, dt)
                # Only apply light drift if target is far away (prevents oscillation)
                if dist > 150:
                    self.x += (combat_center_x - self.x) * 0.005
                self.in_combat = False
            else:
                self.attack_target(self.target, enemy_center_y, enemies)
        else:
            # No target found - advance toward enemy but stay near horizontal center
            if self.is_carthaginian:
                self.x += self.speed * 60 * dt  # Advance right toward Romans
            else:
                self.x -= self.speed * 60 * dt  # Advance left toward Carthaginians

            # Drift HORIZONTALLY toward combat center when no target
            self.x += (combat_center_x - self.x) * 0.02

            # Also try to find any enemy to fight (expand search range)
            for enemy in enemies:
                if enemy.is_alive and not enemy.is_routing and not enemy.has_surrendered:
                    self.target = enemy
                    break

    def update_infantry_formation(self, allies: List['Unit'], enemy_front_x: float, dt: float):
        """Infantry advances in formation toward enemy, maintaining line cohesion"""
        # Get the formation line average X (how far the line has advanced)
        same_type_allies = [a for a in allies if a.is_alive and not a.is_routing
                           and a.unit_type == self.unit_type]

        if not same_type_allies:
            return

        # Update formation cohesion based on nearby allies
        nearby_formation_allies = sum(1 for a in same_type_allies
                                      if self.distance_to(a) < 50 and a.advance_with_line)
        self.formation_cohesion = min(1.0, nearby_formation_allies / 4.0)

        # Get the front of our formation line (furthest advanced unit of same type)
        if self.is_carthaginian:
            front_x = max(a.x for a in same_type_allies)
        else:
            front_x = min(a.x for a in same_type_allies)

        # Always advance toward enemy - target is the enemy front line
        if enemy_front_x:
            target_x = enemy_front_x
        else:
            # No enemy front known, just advance
            target_x = front_x + (50 if self.is_carthaginian else -50)

        # Move toward target but stay with formation line (don't outpace allies too much)
        # If we're ahead of the line average, slow down slightly
        avg_x = sum(a.x for a in same_type_allies) / len(same_type_allies)

        if self.is_carthaginian:
            # If too far ahead, wait for others
            if self.x > avg_x + 30:
                target_x = self.x  # Hold position briefly
            advance_speed = self.speed * 45 * dt
        else:
            # If too far ahead (lower x for Romans), wait for others
            if self.x < avg_x - 30:
                target_x = self.x  # Hold position briefly
            advance_speed = self.speed * 45 * dt

        # Calculate movement
        dx = target_x - self.x
        # Limit advance speed to stay cohesive
        if self.is_carthaginian:
            dx = min(dx, advance_speed)
        else:
            dx = max(dx, -advance_speed)

        # Maintain Y position (keep spread along Y axis)
        dy = (self.initial_y - self.y) * 0.02

        # Apply movement - always move forward!
        self.x += dx
        self.y += dy

    def update_elephant_advance(self, allies: List['Unit'], enemy_front_x: float, dt: float):
        """Elephants advance steadily toward enemy"""
        # Get other elephants
        elephant_allies = [a for a in allies if a.is_alive and not a.is_routing
                          and a.is_elephant()]

        # Target is the enemy front line - charge toward it!
        if enemy_front_x:
            target_x = enemy_front_x
        else:
            # No enemy front known, just advance
            target_x = self.x + (100 if self.is_carthaginian else -100)

        # Calculate average elephant position for cohesion
        if elephant_allies:
            avg_x = sum(a.x for a in elephant_allies) / len(elephant_allies)
            # If too far ahead, slow down slightly to let others catch up
            if self.is_carthaginian and self.x > avg_x + 40:
                target_x = self.x + 10  # Slow advance
            elif not self.is_carthaginian and self.x < avg_x - 40:
                target_x = self.x - 10  # Slow advance

        # Move toward target
        dx = target_x - self.x
        advance_speed = self.speed * 50 * dt

        if self.is_carthaginian:
            dx = min(dx, advance_speed)
        else:
            dx = max(dx, -advance_speed)

        # Maintain Y position (keep spread along Y axis)
        dy = (self.initial_y - self.y) * 0.02

        # Apply movement - elephants charge!
        self.x += dx
        self.y += dy

    def find_flank_target(self, enemies: List['Unit'], enemy_center_y: float) -> Optional['Unit']:
        """Cavalry finds targets on flanks or exposed rear"""
        best_target = None
        best_score = -1

        for enemy in enemies:
            if not enemy.is_alive or enemy.is_routing or enemy.has_surrendered:
                continue

            dist = self.distance_to(enemy)
            if dist > 500:  # Too far
                continue

            # Score based on position - prefer flanks and rear
            score = 100 - dist * 0.1  # Base score from distance

            # Bonus for enemies on the flanks
            if abs(enemy.y - enemy_center_y) > 100:
                score += 30

            # Bonus for rear position
            rear_bonus = self.calculate_attack_angle(enemy)
            score += rear_bonus * 50

            # Prefer enemies already engaged (can't defend well)
            if enemy.in_combat:
                score += 20

            if score > best_score:
                best_score = score
                best_target = enemy

        return best_target

    def find_combat_center(self, allies: List['Unit'], enemies: List['Unit']) -> Tuple[Optional[float], Optional[float]]:
        """Find the center of active combat (where units are engaged) - returns (x, y)"""
        engaged_units = []

        # Find all units currently in combat
        for unit in allies:
            if unit.is_alive and unit.in_combat:
                engaged_units.append(unit)
        for unit in enemies:
            if unit.is_alive and unit.in_combat:
                engaged_units.append(unit)

        if engaged_units:
            center_x = sum(u.x for u in engaged_units) / len(engaged_units)
            center_y = sum(u.y for u in engaged_units) / len(engaged_units)
            return center_x, center_y
        return None, None

    def find_best_target(self, enemies: List['Unit'], _battle_center_y: float = None) -> Optional['Unit']:
        """Find best target - prefer closest enemies, avoid chasing too far left/right"""
        best_target = None
        best_score = -1

        # Horizontal center of battlefield (ignore _battle_center_y, we care about X)
        battle_center_x = SCREEN_WIDTH // 2

        for enemy in enemies:
            if not enemy.is_alive or enemy.is_routing or enemy.has_surrendered:
                continue

            dist = self.distance_to(enemy)
            if dist > 600:  # Too far
                continue

            # Base score from distance (closer is better)
            score = 300 - dist * 0.5

            # STRONG preference for enemies near horizontal center (avoid left/right split)
            enemy_x_dist_from_center = abs(enemy.x - battle_center_x)
            if enemy_x_dist_from_center < 200:
                score += 80  # Big bonus for enemies near horizontal center
            elif enemy_x_dist_from_center < 350:
                score += 40
            else:
                score -= 50  # Penalty for enemies far from center

            # Prefer enemies at similar Y position (maintain Y spread)
            y_diff = abs(enemy.y - self.y)
            if y_diff < 80:
                score += 30  # Bonus for enemies at similar Y

            # Bonus for enemies directly ahead (in X direction)
            if self.is_carthaginian:
                if enemy.x > self.x:  # Enemy is ahead
                    score += 20
            else:
                if enemy.x < self.x:  # Enemy is ahead
                    score += 20

            if score > best_score:
                best_score = score
                best_target = enemy

        return best_target

    def calculate_encirclement(self, allies: List['Unit'], enemy_center_x: float):
        """Calculate bonus for surrounding enemies"""
        # Count allied cavalry on opposite side of enemy formation
        allies_on_left = sum(1 for a in allies if a.is_cavalry() and a.is_alive
                            and a.x < enemy_center_x - 50)
        allies_on_right = sum(1 for a in allies if a.is_cavalry() and a.is_alive
                             and a.x > enemy_center_x + 50)
        allies_above = sum(1 for a in allies if a.is_cavalry() and a.is_alive
                          and a.y < SCREEN_HEIGHT // 2 - 100)
        allies_below = sum(1 for a in allies if a.is_cavalry() and a.is_alive
                          and a.y > SCREEN_HEIGHT // 2 + 100)

        # Encirclement bonus if cavalry on multiple sides
        sides_covered = sum([allies_on_left > 0, allies_on_right > 0,
                            allies_above > 0, allies_below > 0])

        if sides_covered >= 3:
            self.encirclement_bonus = 1.0
        elif sides_covered >= 2:
            self.encirclement_bonus = 0.5
        else:
            self.encirclement_bonus = 0.0

    def update_cavalry_flanking(self, enemies: List['Unit'],
                                enemy_center_y: float, enemy_front_x: float, dt: float):
        """Special flanking movement for cavalry - always moving toward engagement"""
        if not enemies:
            return

        # Find nearest enemy
        nearest_enemy_dist = min((self.distance_to(e) for e in enemies if e.is_alive),
                                 default=float('inf'))

        # If very close to enemy, just charge - don't try to flank
        if nearest_enemy_dist < 100:
            self.is_flanking = False
            self.target = self.find_flank_target(enemies, enemy_center_y)
            if self.target:
                self.move_toward(self.target.x, self.target.y, dt)
            return

        # Determine if we should start flanking
        if not self.is_flanking:
            if nearest_enemy_dist > 150:
                self.is_flanking = True
                self.flank_phase = 0
                # Decide which flank to go to
                self.flank_target_y = enemy_center_y - 280 if self.y < enemy_center_y else enemy_center_y + 280

        if self.is_flanking:
            # Phase 0: Move to flanking position (wide around the enemy) - but also advance!
            if self.flank_phase == 0:
                flank_x, flank_y = self.get_flank_position(enemy_center_y, enemy_front_x)

                # Move toward flank position at full cavalry speed
                self.move_toward(flank_x, flank_y, dt)

                # Check if we've reached the flank OR if we're close enough to enemies
                if abs(self.y - flank_y) < 40 or nearest_enemy_dist < 200:
                    self.flank_phase = 1

            # Phase 1: Circle behind enemy lines - move fast!
            elif self.flank_phase == 1:
                # Move behind enemy formation
                if self.is_carthaginian:
                    target_x = enemy_front_x + 150  # Behind Romans
                else:
                    target_x = enemy_front_x - 150  # Behind Carthaginians

                self.move_toward(target_x, enemy_center_y, dt)  # Also move toward center

                # Check if behind enemy lines OR close enough to charge
                behind_lines = (self.is_carthaginian and self.x > enemy_front_x + 50) or \
                              (not self.is_carthaginian and self.x < enemy_front_x - 50)
                close_enough = nearest_enemy_dist < 120

                if behind_lines or close_enough:
                    self.flank_phase = 2

            # Phase 2: Charge into the rear/flank - ATTACK!
            elif self.flank_phase == 2:
                self.is_flanking = False  # Stop flanking, engage normally
                # Find a rear target and charge
                self.target = self.find_flank_target(enemies, enemy_center_y)
                if self.target:
                    self.move_toward(self.target.x, self.target.y, dt)
        else:
            # If close to enemies, just find a target and fight
            self.target = self.find_flank_target(enemies, enemy_center_y)
            if self.target:
                dist = self.distance_to(self.target)
                engage_range = self.size + self.target.size + 5
                if dist > engage_range:
                    self.move_toward(self.target.x, self.target.y, dt)
                else:
                    self.attack_target(self.target, enemy_center_y, enemies)

    def draw(self, screen: pygame.Surface):
        """Draw the unit"""
        if not self.is_alive:
            return

        # Determine color based on unit type and faction
        if self.is_carthaginian:
            if self.unit_type == UnitType.WAR_ELEPHANT:
                color = DARK_GRAY
            elif self.unit_type == UnitType.CARTHAGE_CAVALRY:
                color = PURPLE
            else:
                color = BLUE
        else:
            if self.unit_type == UnitType.ROMAN_CAVALRY:
                color = ORANGE
            elif self.unit_type == UnitType.ROMAN_VELITES:
                color = (200, 100, 100)
            elif self.unit_type == UnitType.ROMAN_TRIARII:
                color = DARK_RED
            else:
                color = RED

        # Flash white when damaged
        if self.damage_flash > 0:
            color = WHITE

        # Surrendered units are very faded and grayed out
        if self.has_surrendered:
            color = (80, 80, 80)  # Gray for surrendered
        # Routing units are faded
        elif self.is_routing:
            color = tuple(c // 2 for c in color)

        # Draw unit
        pygame.draw.circle(screen, color, (int(self.x), int(self.y)), self.size)

        # Draw flanking indicator for cavalry
        if self.is_cavalry() and self.is_flanking:
            # Yellow ring around flanking cavalry
            pygame.draw.circle(screen, YELLOW, (int(self.x), int(self.y)), self.size + 3, 2)

        # Draw rear attack indicator
        if self.is_flanking_attack:
            # Red "X" marker for flanking attack
            pygame.draw.line(screen, YELLOW, (int(self.x) - 5, int(self.y) - 12),
                           (int(self.x) + 5, int(self.y) - 12), 2)

        # Draw encirclement indicator
        if self.is_cavalry() and self.encirclement_bonus > 0.5:
            # Double ring for encircling cavalry
            pygame.draw.circle(screen, (255, 200, 0), (int(self.x), int(self.y)), self.size + 5, 1)

        # Draw formation indicator for infantry in formation
        if self.is_infantry() and self.advance_with_line:
            # Small horizontal line below unit showing formation status
            pygame.draw.line(screen, (100, 200, 255),
                           (int(self.x) - self.size, int(self.y) + self.size + 3),
                           (int(self.x) + self.size, int(self.y) + self.size + 3), 2)

        # Draw surrender indicator (white flag / X marker)
        if self.has_surrendered:
            # Draw white "X" to show surrender
            pygame.draw.line(screen, WHITE, (int(self.x) - 6, int(self.y) - 6),
                           (int(self.x) + 6, int(self.y) + 6), 2)
            pygame.draw.line(screen, WHITE, (int(self.x) + 6, int(self.y) - 6),
                           (int(self.x) - 6, int(self.y) + 6), 2)
            return  # Don't draw health bar for surrendered units

        # Draw health bar
        bar_width = self.size * 2
        bar_height = 3
        health_percent = self.health / self.max_health
        pygame.draw.rect(screen, RED,
                        (self.x - bar_width//2, self.y - self.size - 8, bar_width, bar_height))
        pygame.draw.rect(screen, GREEN,
                        (self.x - bar_width//2, self.y - self.size - 8,
                         int(bar_width * health_percent), bar_height))


class Army:
    """Collection of units forming an army"""

    def __init__(self, is_carthaginian: bool):
        self.is_carthaginian = is_carthaginian
        self.units: List[Unit] = []

    def add_unit(self, unit: Unit):
        self.units.append(unit)

    def get_alive_units(self) -> List[Unit]:
        return [u for u in self.units if u.is_alive]

    def get_fighting_units(self) -> List[Unit]:
        """Get units that are alive and still fighting (not surrendered or routing)"""
        return [u for u in self.units if u.is_alive and not u.has_surrendered and not u.is_routing]

    def get_active_units(self) -> List[Unit]:
        """Get units that are alive and not surrendered (includes routing)"""
        return [u for u in self.units if u.is_alive and not u.has_surrendered]

    def get_unit_count(self) -> int:
        return len(self.get_alive_units())

    def get_fighting_count(self) -> int:
        """Get count of units still fighting (not surrendered)"""
        return len(self.get_active_units())

    def elephants_have_engaged(self) -> bool:
        """Check if any elephants have engaged the enemy"""
        for unit in self.units:
            if unit.is_alive and unit.is_elephant() and unit.has_engaged:
                return True
        return False

    def front_line_engaged(self) -> bool:
        """Check if front line units have engaged (for armies without elephants)"""
        # Check if infantry have engaged
        engaged_count = 0
        for unit in self.units:
            if unit.is_alive and unit.is_infantry() and unit.has_engaged:
                engaged_count += 1
        # Need at least 5 infantry engaged for cavalry to start flanking
        return engaged_count >= 5

    def get_total_health(self) -> int:
        return sum(u.health for u in self.get_alive_units())

    def get_formation_center(self) -> Tuple[float, float]:
        """Get the center of the army formation"""
        alive = self.get_alive_units()
        if not alive:
            return (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        avg_x = sum(u.x for u in alive) / len(alive)
        avg_y = sum(u.y for u in alive) / len(alive)
        return (avg_x, avg_y)

    def get_front_line_x(self) -> float:
        """Get the x position of the front line"""
        alive = self.get_alive_units()
        if not alive:
            return SCREEN_WIDTH // 2

        if self.is_carthaginian:
            # Carthaginians face right, front is max x
            return max(u.x for u in alive)
        else:
            # Romans face left, front is min x
            return min(u.x for u in alive)

    def apply_terrain(self, terrain: Terrain):
        for unit in self.units:
            unit.apply_terrain_modifiers(terrain)

    def update(self, enemies: List[Unit], enemy_army: 'Army', dt: float):
        """Update all units with enemy formation info for flanking"""
        allies = self.get_alive_units()

        # Get enemy formation data for flanking calculations
        enemy_center = enemy_army.get_formation_center() if enemy_army else None
        enemy_front_x = enemy_army.get_front_line_x() if enemy_army else None

        # Check if main force has engaged (for cavalry to know when to flank)
        # Cavalry waits for infantry OR elephants to make first contact
        if self.is_carthaginian:
            main_force_engaged = self.elephants_have_engaged() or self.front_line_engaged()
        else:
            main_force_engaged = self.front_line_engaged()

        for unit in self.units:
            unit.update(enemies, allies, dt, enemy_center, enemy_front_x, main_force_engaged)

        # Boundary enforcement - units leaving battlefield surrender
        for unit in self.units:
            if unit.is_alive and not unit.has_surrendered:
                # Check if unit is off the battlefield
                if unit.x < 20 or unit.x > SCREEN_WIDTH - 20 or unit.y < 20 or unit.y > SCREEN_HEIGHT - 20:
                    unit.has_surrendered = True
                    unit.is_routing = False

        # Entity collision - push overlapping units apart
        alive_units = [u for u in self.units if u.is_alive and not u.has_surrendered]
        for i, unit in enumerate(alive_units):
            for other in alive_units[i+1:]:
                dx = other.x - unit.x
                dy = other.y - unit.y
                dist = math.sqrt(dx*dx + dy*dy)
                min_dist = unit.size + other.size
                if dist < min_dist and dist > 0:
                    # Push apart
                    overlap = (min_dist - dist) / 2
                    nx = dx / dist
                    ny = dy / dist
                    unit.x -= nx * overlap
                    unit.y -= ny * overlap
                    other.x += nx * overlap
                    other.y += ny * overlap

    def resolve_collision_with(self, other_army: 'Army'):
        """Resolve collisions between two armies"""
        my_units = [u for u in self.units if u.is_alive and not u.has_surrendered]
        other_units = [u for u in other_army.units if u.is_alive and not u.has_surrendered]
        for unit in my_units:
            for other in other_units:
                dx = other.x - unit.x
                dy = other.y - unit.y
                dist = math.sqrt(dx*dx + dy*dy)
                min_dist = unit.size + other.size
                if dist < min_dist and dist > 0:
                    # Push apart (less aggressive for enemies - they're fighting)
                    overlap = (min_dist - dist) * 0.3
                    nx = dx / dist
                    ny = dy / dist
                    unit.x -= nx * overlap
                    unit.y -= ny * overlap
                    other.x += nx * overlap
                    other.y += ny * overlap

    def draw(self, screen: pygame.Surface):
        for unit in self.units:
            unit.draw(screen)


class FormationSlot:
    """A slot in the formation grid where units can be placed"""

    def __init__(self, x: int, y: int, width: int, height: int, row: int, col: int):
        self.rect = pygame.Rect(x, y, width, height)
        self.row = row
        self.col = col
        self.unit_type: Optional[UnitType] = None
        self.count = 0

    def draw(self, screen: pygame.Surface, font: pygame.font.Font):
        # Draw slot background
        color = DARK_GRAY
        if self.unit_type:
            if self.unit_type == UnitType.CARTHAGE_INFANTRY:
                color = BLUE
            elif self.unit_type == UnitType.CARTHAGE_CAVALRY:
                color = PURPLE
            elif self.unit_type == UnitType.WAR_ELEPHANT:
                color = DARK_GRAY

        pygame.draw.rect(screen, color, self.rect)
        pygame.draw.rect(screen, WHITE, self.rect, 2)

        # Draw unit info
        if self.unit_type:
            name = ""
            if self.unit_type == UnitType.CARTHAGE_INFANTRY:
                name = "INF"
            elif self.unit_type == UnitType.CARTHAGE_CAVALRY:
                name = "CAV"
            elif self.unit_type == UnitType.WAR_ELEPHANT:
                name = "ELE"
            text = font.render(f"{name}x{self.count}", True, WHITE)
            text_rect = text.get_rect(center=self.rect.center)
            screen.blit(text, text_rect)


class Button:
    """Simple button class"""

    def __init__(self, x: int, y: int, width: int, height: int, text: str,
                 color: Tuple[int, int, int] = GRAY):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self.hover_color = tuple(min(255, c + 40) for c in color)
        self.is_hovered = False

    def update(self, mouse_pos: Tuple[int, int]):
        self.is_hovered = self.rect.collidepoint(mouse_pos)

    def is_clicked(self, mouse_pos: Tuple[int, int], mouse_clicked: bool) -> bool:
        return self.rect.collidepoint(mouse_pos) and mouse_clicked

    def draw(self, screen: pygame.Surface, font: pygame.font.Font):
        color = self.hover_color if self.is_hovered else self.color
        pygame.draw.rect(screen, color, self.rect)
        pygame.draw.rect(screen, WHITE, self.rect, 2)

        text = font.render(self.text, True, WHITE)
        text_rect = text.get_rect(center=self.rect.center)
        screen.blit(text, text_rect)


class Game:
    """Main game class"""

    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Battle of Bagradas River - 255 BC")
        self.clock = pygame.time.Clock()
        self.running = True

        # Fonts
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 36)
        self.font_small = pygame.font.Font(None, 24)

        # Load terrain backgrounds
        self.bg_plains = pygame.image.load(resource_path("assets/plains.png")).convert()
        self.bg_plains = pygame.transform.scale(self.bg_plains, (SCREEN_WIDTH, SCREEN_HEIGHT))
        self.bg_rocky_hills = pygame.image.load(resource_path("assets/hills.png")).convert()
        self.bg_rocky_hills = pygame.transform.scale(self.bg_rocky_hills, (SCREEN_WIDTH, SCREEN_HEIGHT))

        # Game state
        self.state = GameState.MENU
        self.selected_terrain = Terrain.PLAINS

        # Armies
        self.carthaginian_army: Optional[Army] = None
        self.roman_army: Optional[Army] = None

        # Formation setup
        self.formation_slots: List[FormationSlot] = []
        self.selected_unit_type: Optional[UnitType] = None
        self.unit_counts = {
            UnitType.CARTHAGE_INFANTRY: 90,   # 12,000 historical
            UnitType.CARTHAGE_CAVALRY: 30,    # 4,000 historical
            UnitType.WAR_ELEPHANT: 10         # 100 historical
        }
        self.available_units = dict(self.unit_counts)

        # UI elements
        self.setup_ui()

        # Battle statistics
        self.battle_time = 0
        self.battle_speed = 1.0

        # Low unit count timers (for 60-second auto-victory)
        self.carthage_low_timer = 0.0
        self.roman_low_timer = 0.0

    def setup_ui(self):
        """Setup UI buttons and elements"""
        # Menu buttons
        self.menu_buttons = [
            Button(SCREEN_WIDTH//2 - 150, 400, 300, 60, "Start Battle", DARK_BLUE),
            Button(SCREEN_WIDTH//2 - 150, 480, 300, 60, "Quit", DARK_RED),
        ]

        # Terrain buttons (centered for 2 options)
        self.terrain_buttons = [
            Button(350, 300, 200, 80, "Plains", SAND),
            Button(650, 300, 200, 80, "Rocky Hills", GREEN),
            Button(SCREEN_WIDTH//2 - 100, 500, 200, 50, "Continue", DARK_BLUE),
        ]

        # Formation UI
        self.setup_formation_ui()

        # Unit selection buttons
        self.unit_buttons = [
            Button(50, 600, 120, 50, "Infantry", BLUE),
            Button(180, 600, 120, 50, "Cavalry", PURPLE),
            Button(310, 600, 120, 50, "Elephants", DARK_GRAY),
            Button(50, 660, 120, 50, "Clear Slot", RED),
        ]

        self.start_battle_btn = Button(SCREEN_WIDTH - 200, 650, 150, 50, "Start!", DARK_BLUE)
        self.back_btn = Button(SCREEN_WIDTH - 200, 600, 150, 40, "← Back", GRAY)

        # Battle UI
        self.speed_buttons = [
            Button(10, 10, 60, 30, "1x", GRAY),
            Button(80, 10, 60, 30, "2x", GRAY),
            Button(150, 10, 60, 30, "3x", GRAY),
        ]

        # End screen buttons
        self.end_buttons = [
            Button(SCREEN_WIDTH//2 - 150, 500, 300, 60, "Play Again", DARK_BLUE),
            Button(SCREEN_WIDTH//2 - 150, 580, 300, 60, "Main Menu", GRAY),
        ]

    def setup_formation_ui(self):
        """Setup the formation grid"""
        self.formation_slots = []
        slot_width = 80
        slot_height = 60
        grid_rows = 5
        grid_cols = 7
        start_x = (SCREEN_WIDTH - grid_cols * slot_width) // 2
        start_y = 210  # Moved down to avoid overlapping with instructions

        for row in range(grid_rows):
            for col in range(grid_cols):
                x = start_x + col * slot_width
                y = start_y + row * slot_height
                self.formation_slots.append(FormationSlot(x, y, slot_width, slot_height, row, col))

    def reset_game(self):
        """Reset game state for new battle"""
        self.carthaginian_army = None
        self.roman_army = None
        self.available_units = dict(self.unit_counts)
        self.battle_time = 0
        self.battle_speed = 1.0
        self.carthage_low_timer = 0.0
        self.roman_low_timer = 0.0
        for slot in self.formation_slots:
            slot.unit_type = None
            slot.count = 0

    def create_roman_army(self) -> Army:
        """Create the Roman army with historical formation"""
        army = Army(is_carthaginian=False)

        # Battle area (right side of screen) - keep all units within battlefield
        base_x = SCREEN_WIDTH - 300
        center_y = SCREEN_HEIGHT // 2

        # Rocky hills terrain causes disorganized formations
        if self.selected_terrain == Terrain.ROCKY_HILLS:
            x_noise = 50  # Extra X scatter
            y_noise = 30  # Extra Y scatter
        else:
            x_noise = 0
            y_noise = 0

        # Velites (light infantry skirmishers in front) - 25 units
        for i in range(25):
            x = base_x + random.randint(-30 - x_noise, 30 + x_noise)
            y = center_y - 150 + i * 12 + random.randint(-y_noise, y_noise)
            army.add_unit(Unit(UnitType.ROMAN_VELITES, x, y, False))

        # Hastati (first line) - 35 units (15,000 infantry historical)
        for i in range(35):
            x = base_x + 60 + random.randint(-20 - x_noise, 20 + x_noise)
            y = center_y - 200 + i * 11 + random.randint(-y_noise, y_noise)
            army.add_unit(Unit(UnitType.ROMAN_HASTATI, x, y, False))

        # Principes (second line) - 35 units
        for i in range(35):
            x = base_x + 120 + random.randint(-20 - x_noise, 20 + x_noise)
            y = center_y - 200 + i * 11 + random.randint(-y_noise, y_noise)
            army.add_unit(Unit(UnitType.ROMAN_PRINCIPES, x, y, False))

        # Triarii (reserve line) - 15 units
        for i in range(15):
            x = base_x + 180 + random.randint(-20 - x_noise, 20 + x_noise)
            y = center_y - 90 + i * 12 + random.randint(-y_noise, y_noise)
            army.add_unit(Unit(UnitType.ROMAN_TRIARII, x, y, False))

        # Roman cavalry (flanks - historically very weak: 500 vs 4,000 Carthaginian)
        for i in range(2):
            x = base_x + 100 + random.randint(-20 - x_noise, 20 + x_noise)
            y = center_y - 300 + random.randint(-20 - y_noise, 20 + y_noise)
            army.add_unit(Unit(UnitType.ROMAN_CAVALRY, x, y, False))
        for i in range(3):
            x = base_x + 100 + random.randint(-20 - x_noise, 20 + x_noise)
            y = center_y + 280 + random.randint(-20 - y_noise, 20 + y_noise)
            army.add_unit(Unit(UnitType.ROMAN_CAVALRY, x, y, False))

        return army

    def create_carthaginian_army(self) -> Army:
        """Create Carthaginian army from player's formation"""
        army = Army(is_carthaginian=True)

        # Convert formation grid to battlefield positions
        # TOP rows = FRONT (toward enemy, higher X)
        # BOTTOM rows = REAR (behind, lower X)
        # LEFT/RIGHT columns = battlefield spread (Y position)
        base_x = 200
        center_y = SCREEN_HEIGHT // 2

        for slot in self.formation_slots:
            if slot.unit_type and slot.count > 0:
                # Row determines X position: row 0 (top) = front, row 4 (bottom) = rear
                slot_x = base_x + (4 - slot.row) * 50  # Top rows are further forward
                # Column determines Y position: col 0-6 spread across battlefield
                slot_y = center_y + (slot.col - 3) * 60  # Center column (3) = center of battlefield

                for i in range(slot.count):
                    x = slot_x + random.randint(-20, 20)
                    y = slot_y + random.randint(-25, 25)
                    army.add_unit(Unit(slot.unit_type, x, y, True))

        return army

    def draw_terrain_background(self):
        """Draw terrain-specific background"""
        if self.selected_terrain == Terrain.PLAINS:
            self.screen.fill(SAND)
            # Draw some grass patches
            for i in range(50):
                x = random.randint(0, SCREEN_WIDTH)
                y = random.randint(0, SCREEN_HEIGHT)
                pygame.draw.circle(self.screen, (SAND[0]-10, SAND[1]+20, SAND[2]-10), (x, y), 20)
        elif self.selected_terrain == Terrain.ROCKY_HILLS:
            self.screen.fill(GREEN)
            # Draw hill contours
            for i in range(30):
                x = random.randint(0, SCREEN_WIDTH)
                y = random.randint(0, SCREEN_HEIGHT)
                pygame.draw.ellipse(self.screen, (50, 130, 50), (x-80, y-25, 160, 50))

    def handle_menu(self, events: List[pygame.event.Event], mouse_pos: Tuple[int, int]):
        """Handle menu state"""
        mouse_clicked = any(e.type == pygame.MOUSEBUTTONDOWN for e in events)

        for btn in self.menu_buttons:
            btn.update(mouse_pos)

        if self.menu_buttons[0].is_clicked(mouse_pos, mouse_clicked):
            self.state = GameState.TERRAIN_SELECT
        elif self.menu_buttons[1].is_clicked(mouse_pos, mouse_clicked):
            self.running = False

    def draw_menu(self):
        """Draw menu screen"""
        self.screen.fill(DARK_BROWN)

        # Title
        title = self.font_large.render("Battle of Bagradas River", True, YELLOW)
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, 100))
        self.screen.blit(title, title_rect)

        subtitle = self.font_medium.render("255 BC - Carthage vs Rome", True, WHITE)
        subtitle_rect = subtitle.get_rect(center=(SCREEN_WIDTH//2, 160))
        self.screen.blit(subtitle, subtitle_rect)

        # Historical context - first paragraph (story)
        story_lines = [
            "The year 255 BCE. Carthage, the dominant superpower of the Mediterranean,",
            "has suffered humiliating loss after humiliating loss to a stubborn, staunch,",
            "and comparatively small state: Rome. Realizing the failure of their military",
            "leadership, the Carthaginian Adirim (senate) employed you to turn the tides of this war.",
        ]
        for i, line in enumerate(story_lines):
            text = self.font_small.render(line, True, WHITE)
            text_rect = text.get_rect(center=(SCREEN_WIDTH//2, 220 + i * 22))
            self.screen.blit(text, text_rect)

        # Instructions paragraph
        instruction_lines = [
            "Command the Carthaginian forces against the Roman Republic!",
            "Use your War Elephants, Cavalry, and Infantry wisely.",
            "Choose your terrain and formation to defeat the Roman legions.",
        ]
        for i, line in enumerate(instruction_lines):
            text = self.font_small.render(line, True, WHITE)
            text_rect = text.get_rect(center=(SCREEN_WIDTH//2, 330 + i * 25))
            self.screen.blit(text, text_rect)

        for btn in self.menu_buttons:
            btn.draw(self.screen, self.font_medium)

    def handle_terrain_select(self, events: List[pygame.event.Event], mouse_pos: Tuple[int, int]):
        """Handle terrain selection"""
        mouse_clicked = any(e.type == pygame.MOUSEBUTTONDOWN for e in events)

        for btn in self.terrain_buttons:
            btn.update(mouse_pos)

        if self.terrain_buttons[0].is_clicked(mouse_pos, mouse_clicked):
            self.selected_terrain = Terrain.PLAINS
        elif self.terrain_buttons[1].is_clicked(mouse_pos, mouse_clicked):
            self.selected_terrain = Terrain.ROCKY_HILLS
        elif self.terrain_buttons[2].is_clicked(mouse_pos, mouse_clicked):
            self.state = GameState.FORMATION_SELECT

    def draw_terrain_select(self):
        """Draw terrain selection screen"""
        self.screen.fill(DARK_BROWN)

        title = self.font_large.render("Select Battlefield Terrain", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, 80))
        self.screen.blit(title, title_rect)

        # Terrain descriptions
        descriptions = {
            Terrain.PLAINS: "Flat open ground. Favors cavalry charges and elephant mobility.",
            Terrain.ROCKY_HILLS: "Steep rocky hills. Naturally defensible location. Cavalry and elephants are far less ineffective.",
        }

        for i, btn in enumerate(self.terrain_buttons[:2]):
            btn.draw(self.screen, self.font_medium)

            # Highlight selected
            terrain = [Terrain.PLAINS, Terrain.ROCKY_HILLS][i]
            if terrain == self.selected_terrain:
                pygame.draw.rect(self.screen, YELLOW, btn.rect, 4)

        # Show description of selected terrain
        desc = descriptions[self.selected_terrain]
        desc_text = self.font_small.render(desc, True, WHITE)
        desc_rect = desc_text.get_rect(center=(SCREEN_WIDTH//2, 430))
        self.screen.blit(desc_text, desc_rect)

        self.terrain_buttons[2].draw(self.screen, self.font_medium)

    def handle_formation_select(self, events: List[pygame.event.Event], mouse_pos: Tuple[int, int]):
        """Handle formation setup"""
        mouse_clicked = any(e.type == pygame.MOUSEBUTTONDOWN for e in events)

        # Update buttons
        for btn in self.unit_buttons:
            btn.update(mouse_pos)
        self.start_battle_btn.update(mouse_pos)

        # Unit selection
        if self.unit_buttons[0].is_clicked(mouse_pos, mouse_clicked):
            self.selected_unit_type = UnitType.CARTHAGE_INFANTRY
        elif self.unit_buttons[1].is_clicked(mouse_pos, mouse_clicked):
            self.selected_unit_type = UnitType.CARTHAGE_CAVALRY
        elif self.unit_buttons[2].is_clicked(mouse_pos, mouse_clicked):
            self.selected_unit_type = UnitType.WAR_ELEPHANT
        elif self.unit_buttons[3].is_clicked(mouse_pos, mouse_clicked):
            self.selected_unit_type = None

        # Place units in slots
        if mouse_clicked:
            for slot in self.formation_slots:
                if slot.rect.collidepoint(mouse_pos):
                    if self.selected_unit_type is None:
                        # Clear slot
                        if slot.unit_type:
                            self.available_units[slot.unit_type] += slot.count
                            slot.unit_type = None
                            slot.count = 0
                    elif self.available_units[self.selected_unit_type] > 0:
                        # Add unit to slot (elephants add 2 per click, others add 5)
                        units_per_click = 2 if self.selected_unit_type == UnitType.WAR_ELEPHANT else 5
                        if slot.unit_type == self.selected_unit_type:
                            # Add more to existing
                            add_count = min(units_per_click, self.available_units[self.selected_unit_type])
                            slot.count += add_count
                            self.available_units[self.selected_unit_type] -= add_count
                        else:
                            # Replace slot
                            if slot.unit_type:
                                self.available_units[slot.unit_type] += slot.count
                            add_count = min(units_per_click, self.available_units[self.selected_unit_type])
                            slot.unit_type = self.selected_unit_type
                            slot.count = add_count
                            self.available_units[self.selected_unit_type] -= add_count

        # Start battle
        if self.start_battle_btn.is_clicked(mouse_pos, mouse_clicked):
            # Check if any units placed
            total_placed = sum(slot.count for slot in self.formation_slots if slot.unit_type)
            if total_placed > 0:
                self.start_battle()

        # Back to terrain select
        self.back_btn.update(mouse_pos)
        if self.back_btn.is_clicked(mouse_pos, mouse_clicked):
            # Clear formation and go back
            for slot in self.formation_slots:
                slot.unit_type = None
                slot.count = 0
            self.available_units = dict(self.unit_counts)
            self.state = GameState.TERRAIN_SELECT

    def draw_formation_select(self):
        """Draw formation selection screen"""
        self.screen.fill(DARK_BROWN)

        title = self.font_large.render("Arrange Your Formation", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, 50))
        self.screen.blit(title, title_rect)

        # Instructions
        inst = self.font_small.render("Click a unit type below, then click grid to place. Click again to add more.", True, WHITE)
        inst_rect = inst.get_rect(center=(SCREEN_WIDTH//2, 90))
        self.screen.blit(inst, inst_rect)

        inst2 = self.font_small.render("TOP = Front (toward enemy) | BOTTOM = Rear | LEFT/RIGHT = Flanks", True, YELLOW)
        inst2_rect = inst2.get_rect(center=(SCREEN_WIDTH//2, 115))
        self.screen.blit(inst2, inst2_rect)

        # Ratio note
        ratio_text = self.font_small.render("Scale: 1 Infantry/Cavalry = ~130 soldiers | 1 Elephant = 10 elephants", True, (180, 180, 180))
        ratio_rect = ratio_text.get_rect(center=(SCREEN_WIDTH//2, 140))
        self.screen.blit(ratio_text, ratio_rect)

        # Draw formation grid
        for slot in self.formation_slots:
            slot.draw(self.screen, self.font_small)

        # Draw "ENEMY" indicator (above the grid pointing down)
        enemy_text = self.font_medium.render("ENEMY →", True, RED)
        grid_top_y = 210  # Same as start_y in setup_formation_ui
        self.screen.blit(enemy_text, (SCREEN_WIDTH//2 - 50, grid_top_y - 35))

        # Draw unit selection buttons
        for i, btn in enumerate(self.unit_buttons):
            btn.draw(self.screen, self.font_small)
            if i < 3:
                unit_type = [UnitType.CARTHAGE_INFANTRY, UnitType.CARTHAGE_CAVALRY, UnitType.WAR_ELEPHANT][i]
                if self.selected_unit_type == unit_type:
                    pygame.draw.rect(self.screen, YELLOW, btn.rect, 3)

        # Draw available units
        avail_text = self.font_medium.render("Available Units:", True, WHITE)
        self.screen.blit(avail_text, (500, 600))

        unit_names = {
            UnitType.CARTHAGE_INFANTRY: "Infantry",
            UnitType.CARTHAGE_CAVALRY: "Cavalry",
            UnitType.WAR_ELEPHANT: "Elephants"
        }
        x_offset = 500
        for unit_type, count in self.available_units.items():
            text = self.font_small.render(f"{unit_names[unit_type]}: {count}", True, WHITE)
            self.screen.blit(text, (x_offset, 640))
            x_offset += 120

        # Start and Back buttons
        self.start_battle_btn.draw(self.screen, self.font_medium)
        self.back_btn.draw(self.screen, self.font_small)

        # Terrain indicator
        terrain_text = self.font_small.render(f"Terrain: {self.selected_terrain.name}", True, YELLOW)
        self.screen.blit(terrain_text, (SCREEN_WIDTH - 200, 560))

    def start_battle(self):
        """Initialize and start the battle"""
        self.carthaginian_army = self.create_carthaginian_army()
        self.roman_army = self.create_roman_army()

        # Apply terrain modifiers
        self.carthaginian_army.apply_terrain(self.selected_terrain)
        self.roman_army.apply_terrain(self.selected_terrain)

        self.battle_time = 0
        self.state = GameState.BATTLE

    def handle_battle(self, events: List[pygame.event.Event], mouse_pos: Tuple[int, int], dt: float):
        """Handle battle state"""
        mouse_clicked = any(e.type == pygame.MOUSEBUTTONDOWN for e in events)

        # Speed controls
        for i, btn in enumerate(self.speed_buttons):
            btn.update(mouse_pos)
            if btn.is_clicked(mouse_pos, mouse_clicked):
                self.battle_speed = [1.0, 2.0, 3.0][i]

        # Update armies
        effective_dt = dt * self.battle_speed
        self.battle_time += effective_dt

        # Get units that can still fight (not surrendered) for targeting
        carthage_active = self.carthaginian_army.get_active_units()
        roman_active = self.roman_army.get_active_units()

        self.carthaginian_army.update(roman_active, self.roman_army, effective_dt)
        self.roman_army.update(carthage_active, self.carthaginian_army, effective_dt)

        # Resolve collisions between armies
        self.carthaginian_army.resolve_collision_with(self.roman_army)

        # Check victory conditions based on units still fighting (not surrendered)
        carthage_fighting = self.carthaginian_army.get_fighting_count()
        roman_fighting = self.roman_army.get_fighting_count()

        # Track low unit count timers (< 10 units for 60 seconds = loss)
        if carthage_fighting < 10:
            self.carthage_low_timer += effective_dt
        else:
            self.carthage_low_timer = 0.0

        if roman_fighting < 10:
            self.roman_low_timer += effective_dt
        else:
            self.roman_low_timer = 0.0

        # Victory when enemy has no fighting units left
        if roman_fighting == 0:
            self.state = GameState.VICTORY
        elif carthage_fighting == 0:
            self.state = GameState.DEFEAT
        # Auto-victory after 60 seconds with < 10 units
        elif self.roman_low_timer >= 60.0:
            self.state = GameState.VICTORY
        elif self.carthage_low_timer >= 60.0:
            self.state = GameState.DEFEAT
        # Also check if one side is mostly routing/surrendered
        elif carthage_fighting > 0 and roman_fighting > 0:
            # Check routing proportion of remaining active units
            carthage_routing = sum(1 for u in carthage_active if u.is_routing)
            roman_routing = sum(1 for u in roman_active if u.is_routing)

            # If most remaining units are routing and few left, declare victory
            if roman_fighting < 5 and roman_routing >= roman_fighting:
                self.state = GameState.VICTORY
            elif carthage_fighting < 3 and carthage_routing >= carthage_fighting:
                self.state = GameState.DEFEAT

    def draw_battle(self):
        """Draw battle screen"""
        # Draw terrain background
        if self.selected_terrain == Terrain.PLAINS:
            self.screen.blit(self.bg_plains, (0, 0))
        else:  # ROCKY_HILLS
            self.screen.blit(self.bg_rocky_hills, (0, 0))

        # Draw armies
        self.carthaginian_army.draw(self.screen)
        self.roman_army.draw(self.screen)

        # Draw UI overlay
        pygame.draw.rect(self.screen, (0, 0, 0, 180), (0, 0, SCREEN_WIDTH, 50))

        # Speed buttons
        for i, btn in enumerate(self.speed_buttons):
            btn.draw(self.screen, self.font_small)
            if self.battle_speed == [1.0, 2.0, 3.0][i]:
                pygame.draw.rect(self.screen, YELLOW, btn.rect, 2)

        # Battle stats - show fighting units vs total alive
        carthage_fighting = self.carthaginian_army.get_fighting_count()
        roman_fighting = self.roman_army.get_fighting_count()

        stats_text = self.font_medium.render(
            f"Carthage: {carthage_fighting} fighting | Rome: {roman_fighting} fighting | Time: {int(self.battle_time)}s",
            True, WHITE
        )
        self.screen.blit(stats_text, (250, 10))

        # Show countdown warning if either side is low on units
        if self.roman_low_timer > 0:
            remaining = 60 - int(self.roman_low_timer)
            warn_text = self.font_medium.render(f"Rome collapsing in {remaining}s!", True, YELLOW)
            warn_rect = warn_text.get_rect(center=(SCREEN_WIDTH // 2, 70))
            self.screen.blit(warn_text, warn_rect)
        elif self.carthage_low_timer > 0:
            remaining = 60 - int(self.carthage_low_timer)
            warn_text = self.font_medium.render(f"Carthage collapsing in {remaining}s!", True, YELLOW)
            warn_rect = warn_text.get_rect(center=(SCREEN_WIDTH // 2, 70))
            self.screen.blit(warn_text, warn_rect)

        # Legend
        legend_y = SCREEN_HEIGHT - 100
        pygame.draw.rect(self.screen, (0, 0, 0, 180), (0, legend_y - 10, SCREEN_WIDTH, 110))

        legend_items = [
            (BLUE, "Carthage Infantry"),
            (PURPLE, "Carthage Cavalry"),
            (DARK_GRAY, "War Elephants"),
            (RED, "Roman Infantry"),
            (ORANGE, "Roman Cavalry"),
        ]

        for i, (color, name) in enumerate(legend_items):
            x = 50 + i * 220
            pygame.draw.circle(self.screen, color, (x, legend_y + 15), 10)
            text = self.font_small.render(name, True, WHITE)
            self.screen.blit(text, (x + 20, legend_y + 7))

        # Flanking indicators legend
        flank_text = self.font_small.render(
            "Yellow ring = Flanking | Double ring = Encircling | Blue line = In Formation | X = Surrendered",
            True, YELLOW
        )
        flank_rect = flank_text.get_rect(center=(SCREEN_WIDTH // 2, legend_y + 55))
        self.screen.blit(flank_text, flank_rect)

    def handle_end_screen(self, events: List[pygame.event.Event], mouse_pos: Tuple[int, int]) -> bool:
        """Handle victory/defeat screen. Returns True if state changed (skip drawing)."""
        mouse_clicked = any(e.type == pygame.MOUSEBUTTONDOWN for e in events)

        for btn in self.end_buttons:
            btn.update(mouse_pos)

        if self.end_buttons[0].is_clicked(mouse_pos, mouse_clicked):
            self.reset_game()
            self.state = GameState.TERRAIN_SELECT
            return True  # State changed, skip drawing
        elif self.end_buttons[1].is_clicked(mouse_pos, mouse_clicked):
            self.reset_game()
            self.state = GameState.MENU
            return True  # State changed, skip drawing
        return False

    def draw_end_screen(self):
        """Draw victory/defeat screen"""
        self.screen.fill(DARK_BROWN)

        if self.state == GameState.VICTORY:
            title = self.font_large.render("VICTORY!", True, YELLOW)
            subtitles = [
                "Carthage triumphs over Rome!",
                "For your efforts in this victory...",
                "You get to flee Carthage because the ruling class is getting envious!"
            ]
        else:
            title = self.font_large.render("DEFEAT", True, RED)
            subtitles = ["Rome has crushed the Carthaginian forces..."]

        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, 150))
        self.screen.blit(title, title_rect)

        # Draw all subtitle lines
        for i, line in enumerate(subtitles):
            subtitle = self.font_medium.render(line, True, WHITE)
            subtitle_rect = subtitle.get_rect(center=(SCREEN_WIDTH//2, 200 + i * 30))
            self.screen.blit(subtitle, subtitle_rect)

        # Battle statistics
        carthage_alive = self.carthaginian_army.get_unit_count()
        carthage_surrendered = sum(1 for u in self.carthaginian_army.units if u.is_alive and u.has_surrendered)
        roman_alive = self.roman_army.get_unit_count()
        roman_surrendered = sum(1 for u in self.roman_army.units if u.is_alive and u.has_surrendered)

        stats_lines = [
            f"Battle Duration: {int(self.battle_time)} seconds",
            f"Carthaginian Survivors: {carthage_alive} ({carthage_surrendered} surrendered)",
            f"Roman Survivors: {roman_alive} ({roman_surrendered} surrendered)",
            f"Terrain: {self.selected_terrain.name}",
        ]

        for i, line in enumerate(stats_lines):
            text = self.font_small.render(line, True, WHITE)
            text_rect = text.get_rect(center=(SCREEN_WIDTH//2, 320 + i * 35))
            self.screen.blit(text, text_rect)

        for btn in self.end_buttons:
            btn.draw(self.screen, self.font_medium)

    def run(self):
        """Main game loop"""
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0

            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.state == GameState.BATTLE:
                            self.state = GameState.FORMATION_SELECT
                        elif self.state != GameState.MENU:
                            self.state = GameState.MENU

            mouse_pos = pygame.mouse.get_pos()

            # Handle current state
            if self.state == GameState.MENU:
                self.handle_menu(events, mouse_pos)
                self.draw_menu()
            elif self.state == GameState.TERRAIN_SELECT:
                self.handle_terrain_select(events, mouse_pos)
                self.draw_terrain_select()
            elif self.state == GameState.FORMATION_SELECT:
                self.handle_formation_select(events, mouse_pos)
                self.draw_formation_select()
            elif self.state == GameState.BATTLE:
                self.handle_battle(events, mouse_pos, dt)
                self.draw_battle()
            elif self.state in [GameState.VICTORY, GameState.DEFEAT]:
                state_changed = self.handle_end_screen(events, mouse_pos)
                if not state_changed:
                    self.draw_end_screen()

            pygame.display.flip()

        pygame.quit()


def main():
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
