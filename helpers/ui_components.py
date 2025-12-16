"""Shared pygame UI components and utilities.

This module provides a unified color palette and reusable UI drawing
functions to maintain consistency across all pygame interfaces.
"""

import pygame
from typing import Tuple, Optional

# Unified Color Palette
COLOR_BG = (25, 25, 30)
COLOR_BUTTON = (70, 70, 75)
COLOR_BUTTON_HOVER = (90, 90, 95)
COLOR_BUTTON_ACTIVE = (60, 120, 60)
COLOR_BUTTON_INACTIVE = (80, 80, 80)
COLOR_TEXT = (230, 230, 235)
COLOR_TEXT_DIM = (150, 150, 155)
COLOR_TEXT_ON_BUTTON = (20, 20, 25)
COLOR_BORDER = (120, 120, 125)
COLOR_INDICATOR_ON = (80, 200, 80)
COLOR_INDICATOR_OFF = (200, 80, 80)
COLOR_TOOLTIP_BG = (50, 50, 55)
COLOR_TOOLTIP_BORDER = (150, 150, 155)
COLOR_ROW_HOVER = (45, 45, 50)

# Layout Constants
BUTTON_BORDER_RADIUS = 6
TOOLTIP_PADDING = 8
TOOLTIP_LINE_HEIGHT = 18


def init_font(size: int = 20) -> pygame.font.Font:
    """Initialize and return a pygame font."""
    return pygame.font.SysFont(None, size)


def draw_button(
    surface: pygame.Surface,
    rect: pygame.Rect,
    text: str,
    font: pygame.font.Font,
    bg_color: Tuple[int, int, int] = COLOR_BUTTON,
    text_color: Tuple[int, int, int] = COLOR_TEXT,
    border_radius: int = BUTTON_BORDER_RADIUS,
) -> None:
    """Draw a rounded rectangle button with centered text."""
    try:
        pygame.draw.rect(surface, bg_color, rect, border_radius=border_radius)
    except TypeError:
        # Fallback for older pygame versions without border_radius
        pygame.draw.rect(surface, bg_color, rect)
    
    txt_surf = font.render(text, True, text_color)
    txt_x = rect.x + (rect.width - txt_surf.get_width()) // 2
    txt_y = rect.y + (rect.height - txt_surf.get_height()) // 2
    surface.blit(txt_surf, (txt_x, txt_y))


def draw_circular_button(
    surface: pygame.Surface,
    center: Tuple[int, int],
    radius: int,
    text: str,
    font: pygame.font.Font,
    bg_color: Tuple[int, int, int] = COLOR_BUTTON,
    text_color: Tuple[int, int, int] = COLOR_TEXT_ON_BUTTON,
) -> None:
    """Draw a circular button with centered text."""
    x, y = center
    pygame.draw.circle(surface, bg_color, (x, y), radius)
    
    txt_surf = font.render(text, True, text_color)
    txt_x = x - txt_surf.get_width() // 2
    txt_y = y - txt_surf.get_height() // 2
    surface.blit(txt_surf, (txt_x, txt_y))


def draw_indicator(
    surface: pygame.Surface,
    center: Tuple[int, int],
    radius: int,
    is_active: bool,
    border_color: Tuple[int, int, int] = COLOR_BORDER,
) -> None:
    """Draw a status indicator circle (on/off)."""
    x, y = center
    color = COLOR_INDICATOR_ON if is_active else COLOR_INDICATOR_OFF
    pygame.draw.circle(surface, color, (x, y), radius)
    pygame.draw.circle(surface, border_color, (x, y), radius, 2)


def draw_text(
    surface: pygame.Surface,
    text: str,
    pos: Tuple[int, int],
    font: pygame.font.Font,
    color: Tuple[int, int, int] = COLOR_TEXT,
) -> pygame.Rect:
    """Draw text at the specified position and return its rect."""
    txt_surf = font.render(text, True, color)
    surface.blit(txt_surf, pos)
    return txt_surf.get_rect(topleft=pos)


def draw_centered_text(
    surface: pygame.Surface,
    text: str,
    center_x: int,
    y: int,
    font: pygame.font.Font,
    color: Tuple[int, int, int] = COLOR_TEXT,
) -> pygame.Rect:
    """Draw text centered horizontally at the specified y position."""
    txt_surf = font.render(text, True, color)
    x = center_x - txt_surf.get_width() // 2
    surface.blit(txt_surf, (x, y))
    return txt_surf.get_rect(topleft=(x, y))


def draw_tooltip(
    surface: pygame.Surface,
    lines: list[str],
    pos: Tuple[int, int],
    font: pygame.font.Font,
    max_width: int,
) -> None:
    """Draw a multi-line tooltip at the specified position."""
    if not lines:
        return
    
    # Calculate tooltip dimensions
    txt_width = max((font.render(line, True, COLOR_TEXT).get_width() for line in lines), default=0)
    tooltip_w = min(txt_width + TOOLTIP_PADDING * 2, max_width)
    tooltip_h = len(lines) * TOOLTIP_LINE_HEIGHT + TOOLTIP_PADDING * 2
    
    # Position tooltip (adjust if near edges)
    tx, ty = pos
    screen_w, screen_h = surface.get_size()
    if tx + tooltip_w > screen_w:
        tx = screen_w - tooltip_w - 5
    if ty + tooltip_h > screen_h:
        ty = screen_h - tooltip_h - 5
    
    # Draw tooltip background and border
    tooltip_rect = pygame.Rect(tx, ty, tooltip_w, tooltip_h)
    pygame.draw.rect(surface, COLOR_TOOLTIP_BG, tooltip_rect)
    pygame.draw.rect(surface, COLOR_TOOLTIP_BORDER, tooltip_rect, 1)
    
    # Draw text lines
    text_y = ty + TOOLTIP_PADDING
    for line in lines:
        draw_text(surface, line, (tx + TOOLTIP_PADDING, text_y), font, COLOR_TEXT)
        text_y += TOOLTIP_LINE_HEIGHT


def draw_checkbox(
    surface: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    is_checked: bool,
    font: pygame.font.Font,
    bg_color: Tuple[int, int, int] = COLOR_BUTTON,
    check_color_on: Tuple[int, int, int] = COLOR_INDICATOR_OFF,
    check_color_off: Tuple[int, int, int] = COLOR_INDICATOR_ON,
    text_color: Tuple[int, int, int] = COLOR_TEXT,
) -> None:
    """Draw a checkbox with label."""
    pygame.draw.rect(surface, bg_color, rect)
    
    # Draw checkbox square
    box_size = rect.height - 8
    box_color = check_color_on if is_checked else check_color_off
    pygame.draw.rect(surface, box_color, (rect.x + 4, rect.y + 4, box_size, box_size))
    
    # Draw label
    lbl = font.render(label, True, text_color)
    surface.blit(lbl, (rect.x + rect.height, rect.y + 2))


def draw_row_highlight(
    surface: pygame.Surface,
    rect: pygame.Rect,
    mouse_pos: Tuple[int, int],
    hover_color: Tuple[int, int, int] = COLOR_ROW_HOVER,
) -> bool:
    """Draw a highlight if mouse is over the rect. Returns True if hovering."""
    if rect.collidepoint(mouse_pos):
        pygame.draw.rect(surface, hover_color, rect)
        return True
    return False


def create_window(
    width: int,
    height: int,
    title: str,
    bg_color: Tuple[int, int, int] = COLOR_BG,
) -> Tuple[pygame.Surface, pygame.time.Clock]:
    """Initialize pygame and create a window with the specified parameters."""
    pygame.init()
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption(title)
    clock = pygame.time.Clock()
    return screen, clock
