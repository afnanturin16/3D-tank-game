from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import math
import random
import time
import numpy as np

# Game Constants
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800
MAP_SIZE = 1000
FOV = 60

# Game States
class GameState:
    def __init__(self):
        self.player = None
        self.enemies = []
        self.bullets = []
        self.trees = []
        self.stones = []
        self.powerups = []
        self.fighter_plane = None
        self.sky_bullets = []
        self.score = 0
        self.kills = 0
        self.game_over = False
        self.camera_mode = 'third_person'  # 'third_person', 'first_person', 'top_down'
        self.mini_map_enabled = True

class Tank:
    def __init__(self, x, y, z, is_player=False):
        self.position = np.array([x, y, z], dtype=np.float64)
        self.rotation = 0  # Tank body rotation
        self.turret_rotation = 0  # Separate turret rotation
        self.health = 100
        self.is_player = is_player
        self.last_shot_time = 0
        self.shoot_cooldown = 0.5
        self.is_alive = True
        
    def draw(self):
        if not self.is_alive:
            return
            
        glPushMatrix()
        glTranslatef(*self.position)
        glRotatef(self.rotation, 0, 0, 1)
        
        # Draw tank tracks
        glColor3f(0.2, 0.2, 0.2)
        # Left track
        glPushMatrix()
        glTranslatef(-8, 0, 2)
        glScalef(20, 4, 4)
        glutSolidCube(1)
        glPopMatrix()
        
        # Right track
        glPushMatrix()
        glTranslatef(8, 0, 2)
        glScalef(20, 4, 4)
        glutSolidCube(1)
        glPopMatrix()
        
        # Draw tank body
        glColor3f(0.2, 0.5, 0.2) if self.is_player else glColor3f(0.8, 0.2, 0.2)
        glPushMatrix()
        glTranslatef(0, 0, 6)
        glScalef(15, 12, 6)
        glutSolidCube(1)
        glPopMatrix()
        
        # Draw tank turret
        glPushMatrix()
        glTranslatef(0, 0, 12)
        glRotatef(self.turret_rotation, 0, 0, 1)
        
        # Turret base (rotating part)
        glColor3f(0.3, 0.3, 0.3)
        glutSolidSphere(8, 16, 16)
        
        # Main gun
        glPushMatrix()
        glTranslatef(0, 0, 0)  # Center of turret
        glRotatef(90, 0, 1, 0)  # Point forward
        gluCylinder(gluNewQuadric(), 2, 2, 25, 12, 2)
        glPopMatrix()
        
        glPopMatrix()
        glPopMatrix()
        
    def move(self, direction):
        if not self.is_alive:
            return
            
        # Calculate new position
        move_angle = math.radians(self.rotation)
        new_pos = self.position + direction * 5 * np.array([
            math.cos(move_angle),
            math.sin(move_angle),
            0
        ])
        
        # Check collision before moving
        if not check_collision(new_pos):
            self.position = new_pos
            
    def rotate_body(self, angle):
        if not self.is_alive:
            return
        self.rotation = (self.rotation + angle) % 360
        
    def rotate_turret(self, angle):
        if not self.is_alive:
            return
        self.turret_rotation = (self.turret_rotation + angle) % 360
        
    def shoot(self):
        if not self.is_alive or not self.can_shoot():
            return
            
        # Use turret rotation for shooting direction
        total_rotation = (self.rotation + self.turret_rotation) % 360
        angle_rad = math.radians(total_rotation)
        direction = np.array([
            math.cos(angle_rad),
            math.sin(angle_rad),
            0
        ])
        
        # Calculate bullet spawn position at the end of the gun barrel
        bullet_pos = self.position.copy()
        # Add height to reach turret center
        bullet_pos[2] += 12
        # Move to gun tip (25 units forward from turret center)
        bullet_pos[0] += 25 * math.cos(angle_rad)
        bullet_pos[1] += 25 * math.sin(angle_rad)
        
        bullet = Bullet(bullet_pos, direction, from_player=self.is_player)
        game_state.bullets.append(bullet)
        self.last_shot_time = time.time()
        
    def can_shoot(self):
        return time.time() - self.last_shot_time > self.shoot_cooldown
        
    def take_damage(self, damage):
        self.health -= damage
        if self.health <= 0:
            self.health = 0
            self.is_alive = False
            if not self.is_player:
                game_state.score += 100
                game_state.kills += 1
                # Respawn enemy tank at random location
                self.respawn()
    
    def respawn(self):
        if not self.is_player:
            self.position = np.array([
                random.uniform(-MAP_SIZE/2, MAP_SIZE/2),
                random.uniform(-MAP_SIZE/2, MAP_SIZE/2),
                0
            ])
            self.health = 100
            self.is_alive = True

class Bullet:
    def __init__(self, position, direction, from_player=False, from_plane=False):
        self.position = position.astype(np.float64)
        self.direction = direction.astype(np.float64)
        self.speed = 10
        self.damage = 25
        self.from_player = from_player
        self.from_plane = from_plane
        
    def update(self):
        self.position += self.direction * self.speed
        
    def draw(self):
        glPushMatrix()
        glTranslatef(*self.position)
        glColor3f(1, 1, 0)
        glutSolidSphere(1, 8, 8)
        glPopMatrix()
        
    def check_collisions(self):
        # Check collision with tanks
        for enemy in game_state.enemies:
            if enemy.is_alive:
                dist = np.linalg.norm(self.position - enemy.position)
                if dist < 15:  # Hit radius
                    if self.from_player or self.from_plane:
                        enemy.take_damage(self.damage)
                        return True
        
        # Check collision with player
        if not self.from_player and not self.from_plane:
            dist = np.linalg.norm(self.position - game_state.player.position)
            if dist < 15:
                game_state.player.take_damage(self.damage)
                return True
        return False

class FighterPlane:
    def __init__(self):
        self.position = np.array([0, 0, 200], dtype=np.float64)
        self.direction = np.array([1, 0, 0], dtype=np.float64)
        self.speed = 5
        self.last_shot_time = 0
        self.shoot_cooldown = 1.0
        
    def update(self):
        self.position += self.direction * self.speed
        if abs(self.position[0]) > MAP_SIZE/2:
            self.direction *= -1
        
        # Shoot at random intervals
        if time.time() - self.last_shot_time > self.shoot_cooldown:
            self.shoot()
            
    def draw(self):
        glPushMatrix()
        glTranslatef(*self.position)
        glRotatef(math.degrees(math.atan2(self.direction[1], self.direction[0])), 0, 0, 1)
        
        # Draw plane body
        glColor3f(0.5, 0.5, 0.7)
        glPushMatrix()
        glScalef(4.0, 1.0, 1.0)
        glutSolidCube(10)
        glPopMatrix()
        
        # Draw wings
        glPushMatrix()
        glTranslatef(0, 0, 0)
        glScalef(1.0, 3.0, 0.2)
        glutSolidCube(10)
        glPopMatrix()
        
        glPopMatrix()
            
    def shoot(self):
        # Find closest enemy
        closest_enemy = None
        min_dist = float('inf')
        for enemy in game_state.enemies:
            if enemy.is_alive:
                dist = np.linalg.norm(self.position[:2] - enemy.position[:2])
                if dist < min_dist:
                    min_dist = dist
                    closest_enemy = enemy
        
        if closest_enemy:
            direction = closest_enemy.position - self.position
            direction[2] = -0.2  # Angle downward
            direction = direction / np.linalg.norm(direction)
            bullet = Bullet(self.position.copy(), direction, from_plane=True)
            game_state.sky_bullets.append(bullet)
            self.last_shot_time = time.time()

# Initialize game state
game_state = GameState()

def init():
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glEnable(GL_COLOR_MATERIAL)
    glShadeModel(GL_SMOOTH)
    
    # Set up better lighting
    glLightfv(GL_LIGHT0, GL_POSITION, [1000.0, 1000.0, 2000.0, 0.0])
    glLightfv(GL_LIGHT0, GL_AMBIENT, [0.4, 0.4, 0.4, 1.0])
    glLightfv(GL_LIGHT0, GL_DIFFUSE, [1.0, 1.0, 1.0, 1.0])
    glLightfv(GL_LIGHT0, GL_SPECULAR, [0.5, 0.5, 0.5, 1.0])
    
    # Set material properties
    glMaterialfv(GL_FRONT, GL_AMBIENT, [0.2, 0.2, 0.2, 1.0])
    glMaterialfv(GL_FRONT, GL_DIFFUSE, [0.8, 0.8, 0.8, 1.0])
    glMaterialfv(GL_FRONT, GL_SPECULAR, [0.0, 0.0, 0.0, 1.0])
    glMaterialf(GL_FRONT, GL_SHININESS, 0.0)
    
    # Initialize game objects
    game_state.player = Tank(0, 0, 0, is_player=True)
    game_state.fighter_plane = FighterPlane()
    
    # Create more enemy tanks (increased from 3 to 6)
    for _ in range(6):
        # Ensure enemies spawn away from player
        while True:
            x = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
            y = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
            # Check if spawn point is far enough from player
            if math.hypot(x, y) > 100:  # Minimum 100 units from player
                game_state.enemies.append(Tank(x, y, 0))
                break
    
    # Create more obstacles
    # Trees in clusters
    for _ in range(5):  # 5 clusters of trees
        cluster_x = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        cluster_y = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        
        # Add 4-6 trees per cluster
        trees_in_cluster = random.randint(4, 6)
        for _ in range(trees_in_cluster):
            x = cluster_x + random.uniform(-30, 30)
            y = cluster_y + random.uniform(-30, 30)
            game_state.trees.append((x, y))
    
    # Individual trees scattered around
    for _ in range(20):
        x = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        y = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        game_state.trees.append((x, y))
    
    # Stone formations
    for _ in range(4):  # 4 stone formations
        formation_x = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        formation_y = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        
        # Add 3-5 stones per formation
        stones_in_formation = random.randint(3, 5)
        for _ in range(stones_in_formation):
            x = formation_x + random.uniform(-15, 15)
            y = formation_y + random.uniform(-15, 15)
            game_state.stones.append((x, y))
    
    # Individual stones scattered around
    for _ in range(15):
        x = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        y = random.uniform(-MAP_SIZE/2 + 50, MAP_SIZE/2 - 50)
        game_state.stones.append((x, y))

def draw_sky():
    glPushMatrix()
    
    # Draw sky dome
    glColor3f(0.529, 0.808, 0.922)  # Sky blue
    radius = MAP_SIZE * 1.5
    height = radius * 0.7
    slices = 32
    stacks = 16
    
    # Draw dome
    for i in range(stacks):
        lat0 = math.pi * (-0.5 + float(i) / stacks)
        z0 = math.sin(lat0)
        zr0 = math.cos(lat0)
        
        lat1 = math.pi * (-0.5 + float(i+1) / stacks)
        z1 = math.sin(lat1)
        zr1 = math.cos(lat1)
        
        glBegin(GL_QUAD_STRIP)
        for j in range(slices + 1):
            lng = 2 * math.pi * float(j) / slices
            x = math.cos(lng)
            y = math.sin(lng)
            
            # Gradient sky color
            if i < stacks/2:
                t = float(i) / (stacks/2)
                glColor3f(0.529 * (1-t) + 0.2 * t, 
                         0.808 * (1-t) + 0.4 * t, 
                         0.922 * (1-t) + 0.8 * t)
            else:
                t = float(i-stacks/2) / (stacks/2)
                glColor3f(0.2 * (1-t) + 0.1 * t,
                         0.4 * (1-t) + 0.2 * t,
                         0.8 * (1-t) + 0.4 * t)
            
            glVertex3f(x * zr0 * radius, y * zr0 * radius, z0 * height)
            glVertex3f(x * zr1 * radius, y * zr1 * radius, z1 * height)
        glEnd()
    
    # Draw clouds
    glPushMatrix()
    glTranslatef(0, 0, height * 0.3)
    draw_clouds()
    glPopMatrix()
    
    glPopMatrix()

def draw_clouds():
    global cloud_positions
    if not hasattr(draw_clouds, 'cloud_positions'):
        # Initialize cloud positions if not exists
        draw_clouds.cloud_positions = []
        for _ in range(20):
            x = random.uniform(-MAP_SIZE, MAP_SIZE)
            y = random.uniform(-MAP_SIZE, MAP_SIZE)
            size = random.uniform(50, 150)
            draw_clouds.cloud_positions.append((x, y, size))
    
    glColor4f(1.0, 1.0, 1.0, 0.7)  # White, semi-transparent
    for x, y, size in draw_clouds.cloud_positions:
        glPushMatrix()
        glTranslatef(x, y, 0)
        
        # Draw cloud puffs
        for dx, dy in [(0,0), (size*0.5,0), (-size*0.5,0), (0,size*0.3), (0,-size*0.3)]:
            glPushMatrix()
            glTranslatef(dx, dy, 0)
            glutSolidSphere(size * 0.3, 8, 8)
            glPopMatrix()
        
        glPopMatrix()

def draw_tank_interior():
    if game_state.camera_mode != 'first_person':
        return
        
    # Save current matrices
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluPerspective(60, WINDOW_WIDTH/WINDOW_HEIGHT, 0.1, 100.0)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    # Move view slightly back
    glTranslatef(0, 0, -2)
    
    # Draw tank interior frame
    glColor3f(0.2, 0.2, 0.2)
    glBegin(GL_QUADS)
    # Left frame
    glVertex3f(-1.2, -0.9, 0)
    glVertex3f(-0.9, -0.7, 0)
    glVertex3f(-0.9, 0.7, 0)
    glVertex3f(-1.2, 0.9, 0)
    # Right frame
    glVertex3f(1.2, -0.9, 0)
    glVertex3f(0.9, -0.7, 0)
    glVertex3f(0.9, 0.7, 0)
    glVertex3f(1.2, 0.9, 0)
    # Top frame
    glVertex3f(-1.2, 0.9, 0)
    glVertex3f(1.2, 0.9, 0)
    glVertex3f(0.9, 0.7, 0)
    glVertex3f(-0.9, 0.7, 0)
    # Bottom frame
    glVertex3f(-1.2, -0.9, 0)
    glVertex3f(1.2, -0.9, 0)
    glVertex3f(0.9, -0.7, 0)
    glVertex3f(-0.9, -0.7, 0)
    glEnd()
    
    # Draw gun sight
    glColor3f(0, 1, 0)  # Green sight
    glLineWidth(2.0)
    
    # Cross hair
    glBegin(GL_LINES)
    # Vertical line
    glVertex3f(0, 0.2, 0)
    glVertex3f(0, -0.2, 0)
    # Horizontal line
    glVertex3f(-0.2, 0, 0)
    glVertex3f(0.2, 0, 0)
    glEnd()
    
    # Draw circular sight
    radius = 0.1
    segments = 32
    glBegin(GL_LINE_LOOP)
    for i in range(segments):
        theta = 2.0 * math.pi * i / segments
        x = radius * math.cos(theta)
        y = radius * math.sin(theta)
        glVertex3f(x, y, 0)
    glEnd()
    
    # Draw range markers
    glBegin(GL_LINES)
    for i in range(1, 4):
        y = i * 0.1
        glVertex3f(-0.05, y, 0)
        glVertex3f(0.05, y, 0)
        glVertex3f(-0.05, -y, 0)
        glVertex3f(0.05, -y, 0)
    glEnd()
    
    # Draw tank interior details
    glColor3f(0.3, 0.3, 0.3)
    # Draw control panel
    glBegin(GL_QUADS)
    glVertex3f(-0.8, -0.7, 0)
    glVertex3f(0.8, -0.7, 0)
    glVertex3f(0.6, -0.5, 0)
    glVertex3f(-0.6, -0.5, 0)
    glEnd()
    
    # Reset matrices
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glPopMatrix()

def draw_scene():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    
    # Set up camera based on mode
    if game_state.camera_mode == 'third_person':
        camera_distance = 100
        camera_height = 50
        look_at = game_state.player.position
        camera_pos = look_at + np.array([
            -camera_distance * math.cos(math.radians(game_state.player.rotation)),
            -camera_distance * math.sin(math.radians(game_state.player.rotation)),
            camera_height
        ])
        gluLookAt(*camera_pos, *look_at, 0, 0, 1)
    elif game_state.camera_mode == 'first_person':
        camera_pos = game_state.player.position + np.array([0, 0, 25])
        total_rotation = game_state.player.rotation + game_state.player.turret_rotation
        look_at = camera_pos + np.array([
            50 * math.cos(math.radians(total_rotation)),
            50 * math.sin(math.radians(total_rotation)),
            0
        ])
        gluLookAt(*camera_pos, *look_at, 0, 0, 1)
    else:  # top_down
        gluLookAt(0, 0, 500, 0, 0, 0, 0, 1, 0)
    
    # Reset lighting position for this frame
    glLightfv(GL_LIGHT0, GL_POSITION, [1000.0, 1000.0, 2000.0, 0.0])
    
    # Draw sky first
    draw_sky()
    
    # Draw ground with better lighting and color
    glNormal3f(0, 0, 1)  # Set normal for proper lighting
    glBegin(GL_QUADS)
    ground_size = MAP_SIZE/2
    tile_size = 50.0
    
    for x in range(-int(ground_size/tile_size), int(ground_size/tile_size)):
        for y in range(-int(ground_size/tile_size), int(ground_size/tile_size)):
            # Alternate colors for texture effect
            if (x + y) % 2 == 0:
                glColor3f(0.4, 0.6, 0.3)  # Lighter green
            else:
                glColor3f(0.35, 0.55, 0.25)  # Darker green
                
            x1, y1 = x * tile_size, y * tile_size
            x2, y2 = (x + 1) * tile_size, (y + 1) * tile_size
            
            glVertex3f(x1, y1, 0)
            glVertex3f(x2, y1, 0)
            glVertex3f(x2, y2, 0)
            glVertex3f(x1, y2, 0)
    glEnd()
    
    # Draw game objects
    game_state.player.draw()
    for enemy in game_state.enemies:
        enemy.draw()
    for bullet in game_state.bullets:
        bullet.draw()
    for bullet in game_state.sky_bullets:
        bullet.draw()
    game_state.fighter_plane.draw()
    
    # Draw obstacles
    for tree in game_state.trees:
        draw_tree(*tree)
    for stone in game_state.stones:
        draw_stone(*stone)
    
    # Draw tank interior and gun sight for first person view
    draw_tank_interior()
    
    # Draw UI
    draw_hud()
    
    glutSwapBuffers()

def draw_tree(x, y):
    glPushMatrix()
    glTranslatef(x, y, 0)
    
    # Draw trunk
    glColor3f(0.5, 0.3, 0.2)
    gluCylinder(gluNewQuadric(), 2, 2, 20, 8, 1)
    
    # Draw leaves
    glTranslatef(0, 0, 20)
    glColor3f(0.0, 0.8, 0.0)
    glutSolidCone(10, 30, 10, 10)
    
    glPopMatrix()

def draw_stone(x, y):
    glPushMatrix()
    glTranslatef(x, y, 0)
    glColor3f(0.5, 0.5, 0.5)
    glutSolidSphere(5, 10, 10)
    glPopMatrix()

def draw_hud():
    # Switch to 2D projection for HUD
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0, WINDOW_WIDTH, WINDOW_HEIGHT, 0, -1, 1)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    
    # Draw health bar
    glColor3f(1, 0, 0)
    glBegin(GL_QUADS)
    glVertex2f(10, 10)
    glVertex2f(10 + game_state.player.health * 2, 10)
    glVertex2f(10 + game_state.player.health * 2, 30)
    glVertex2f(10, 30)
    glEnd()
    
    # Draw score and kills
    glColor3f(1, 1, 1)
    draw_text(10, 50, f"Score: {game_state.score}")
    draw_text(10, 70, f"Kills: {game_state.kills}")
    
    # Draw mini-map
    if game_state.mini_map_enabled:
        draw_mini_map()
    
    # Draw game over text
    if game_state.game_over:
        draw_text(WINDOW_WIDTH/2 - 100, WINDOW_HEIGHT/2, "GAME OVER")
        draw_text(WINDOW_WIDTH/2 - 150, WINDOW_HEIGHT/2 + 30, "Press R to Restart")
    
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

def draw_text(x, y, text):
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

def draw_mini_map():
    map_size = 150
    margin = 20
    glColor4f(0, 0, 0, 0.5)
    
    # Draw mini-map background
    glBegin(GL_QUADS)
    glVertex2f(WINDOW_WIDTH - map_size - margin, margin)
    glVertex2f(WINDOW_WIDTH - margin, margin)
    glVertex2f(WINDOW_WIDTH - margin, margin + map_size)
    glVertex2f(WINDOW_WIDTH - map_size - margin, margin + map_size)
    glEnd()
    
    # Draw player (white dot)
    map_x = WINDOW_WIDTH - map_size - margin + (game_state.player.position[0] + MAP_SIZE/2) * map_size/MAP_SIZE
    map_y = margin + (game_state.player.position[1] + MAP_SIZE/2) * map_size/MAP_SIZE
    glColor3f(1, 1, 1)
    draw_dot(map_x, map_y, 4)
    
    # Draw enemies (red dots)
    glColor3f(1, 0, 0)
    for enemy in game_state.enemies:
        if enemy.is_alive:
            map_x = WINDOW_WIDTH - map_size - margin + (enemy.position[0] + MAP_SIZE/2) * map_size/MAP_SIZE
            map_y = margin + (enemy.position[1] + MAP_SIZE/2) * map_size/MAP_SIZE
            draw_dot(map_x, map_y, 3)
    
    # Draw fighter plane (blue dot)
    glColor3f(0, 0, 1)
    map_x = WINDOW_WIDTH - map_size - margin + (game_state.fighter_plane.position[0] + MAP_SIZE/2) * map_size/MAP_SIZE
    map_y = margin + (game_state.fighter_plane.position[1] + MAP_SIZE/2) * map_size/MAP_SIZE
    draw_dot(map_x, map_y, 3)

def draw_dot(x, y, size):
    glBegin(GL_QUADS)
    glVertex2f(x - size, y - size)
    glVertex2f(x + size, y - size)
    glVertex2f(x + size, y + size)
    glVertex2f(x - size, y + size)
    glEnd()

def check_collision(position):
    # Check collision with trees and stones
    for obstacle in game_state.trees + game_state.stones:
        if math.hypot(position[0] - obstacle[0], position[1] - obstacle[1]) < 15:
            return True
    return False

def update(value):
    if not game_state.game_over:
        # Update cloud positions for animation
        if hasattr(draw_clouds, 'cloud_positions'):
            for i, (x, y, size) in enumerate(draw_clouds.cloud_positions):
                # Move clouds slowly
                new_x = x + 0.5
                if new_x > MAP_SIZE:
                    new_x = -MAP_SIZE
                draw_clouds.cloud_positions[i] = (new_x, y, size)
        
        # Update fighter plane
        game_state.fighter_plane.update()
        
        # Update all bullets
        all_bullets = game_state.bullets + game_state.sky_bullets
        for bullet in all_bullets[:]:
            bullet.update()
            if bullet.check_collisions():
                if bullet in game_state.bullets:
                    game_state.bullets.remove(bullet)
                else:
                    game_state.sky_bullets.remove(bullet)
                continue
            
            if abs(bullet.position[0]) > MAP_SIZE/2 or abs(bullet.position[1]) > MAP_SIZE/2:
                if bullet in game_state.bullets:
                    game_state.bullets.remove(bullet)
                else:
                    game_state.sky_bullets.remove(bullet)
        
        # Update AI enemies
        for enemy in game_state.enemies:
            if enemy.is_alive:
                dx = game_state.player.position[0] - enemy.position[0]
                dy = game_state.player.position[1] - enemy.position[1]
                target_angle = math.degrees(math.atan2(dy, dx))
                enemy.rotation = target_angle
                
                if math.hypot(dx, dy) < 200 and enemy.can_shoot():
                    enemy.shoot()
        
        if game_state.player.health <= 0:
            game_state.game_over = True
    
    glutPostRedisplay()
    glutTimerFunc(16, update, 0)

def keyboard(key, x, y):
    if not game_state.game_over:
        if key == b'w':
            game_state.player.move(1)
        elif key == b's':
            game_state.player.move(-1)
        elif key == b'a':
            if game_state.camera_mode == 'first_person':
                game_state.player.rotate_turret(-5)  # In first person, A/D control turret
            else:
                game_state.player.rotate_body(5)
        elif key == b'd':
            if game_state.camera_mode == 'first_person':
                game_state.player.rotate_turret(5)  # In first person, A/D control turret
            else:
                game_state.player.rotate_body(-5)
        elif key == b'q':
            if game_state.camera_mode != 'first_person':
                game_state.player.rotate_turret(5)
        elif key == b'e':
            if game_state.camera_mode != 'first_person':
                game_state.player.rotate_turret(-5)
        elif key == b' ':
            game_state.player.shoot()
        elif key == b'c':
            cycle_camera_mode()
        elif key == b'v':  # Add key to rotate tank body in first person view
            if game_state.camera_mode == 'first_person':
                game_state.player.rotate_body(5)
        elif key == b'b':  # Add key to rotate tank body in first person view
            if game_state.camera_mode == 'first_person':
                game_state.player.rotate_body(-5)
    elif key == b'r':
        reset_game()

def special(key, x, y):
    if not game_state.game_over:
        if key == GLUT_KEY_LEFT:
            game_state.player.rotate_turret(5)
        elif key == GLUT_KEY_RIGHT:
            game_state.player.rotate_turret(-5)

def cycle_camera_mode():
    modes = ['third_person', 'first_person', 'top_down']
    current_index = modes.index(game_state.camera_mode)
    game_state.camera_mode = modes[(current_index + 1) % len(modes)]

def reset_game():
    global game_state
    game_state = GameState()
    init()

def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutCreateWindow(b"3D Tank Battle")
    
    init()
    
    glutDisplayFunc(draw_scene)
    glutKeyboardFunc(keyboard)
    glutSpecialFunc(special)
    glutTimerFunc(0, update, 0)
    
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(FOV, WINDOW_WIDTH/WINDOW_HEIGHT, 0.1, 2000.0)
    glMatrixMode(GL_MODELVIEW)
    
    glutMainLoop()

if __name__ == "__main__":
    main() 