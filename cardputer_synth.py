#!/usr/bin/env python3
"""
Cardputer Polyphonic Synth
A nice UI with on-screen piano keys and polyphonic sound

Requirements:
    pip install pygame numpy sounddevice

Run locally to test, then adapt display/input for Cardputer.
"""

import pygame
import numpy as np
import sounddevice as sd
from threading import Thread
import time

# ─── Configuration ───────────────────────────────────────────────────────────
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 500
SAMPLE_RATE = 44100
AUDIO_BUFFER = 1024

# Colors
BG_COLOR = (30, 30, 40)
PANEL_COLOR = (45, 45, 60)
WHITE_KEY = (250, 250, 255)
BLACK_KEY = (25, 25, 35)
HIGHLIGHT = (100, 200, 255)
PRESSED_WHITE = (180, 220, 255)
PRESSED_BLACK = (80, 140, 200)
TEXT_COLOR = (200, 200, 220)
ACCENT_COLOR = (255, 140, 180)

# ─── Audio Engine ───────────────────────────────────────────────────────────
class PolySynth:
    def __init__(self):
        self.active_notes = {}  # note -> (oscillator, envelope)
        self.volume = 0.3
        self.waveform = "sawtooth"  # sine, square, sawtooth, triangle
        
    def note_to_freq(self, note):
        return 440 * (2 ** ((note - 69) / 12))
    
    def generate_tone(self, freq, samples, phase=0):
        t = np.arange(samples) / SAMPLE_RATE
        t += phase
        
        if self.waveform == "sine":
            wave = np.sin(2 * np.pi * freq * t)
        elif self.waveform == "square":
            wave = np.sign(np.sin(2 * np.pi * freq * t))
        elif self.waveform == "sawtooth":
            wave = 2 * (freq * t % 1) - 1
        else:  # triangle
            wave = 2 * np.abs(2 * (freq * t % 1) - 1) - 1
        
        return wave
    
    def audio_callback(self, outdata, frames, time_info, status):
        mixed = np.zeros(frames)
        
        # Mix all active notes
        notes_to_remove = []
        for note, (freq, start_time, env_state) in list(self.active_notes.items()):
            if env_state == "released":
                notes_to_remove.append(note)
                continue
            
            phase = (start_time * SAMPLE_RATE) % (freq / SAMPLE_RATE * frames)
            tone = self.generate_tone(freq, frames, phase / SAMPLE_RATE)
            
            # Simple envelope (attack/release)
            envelope = np.ones(frames)
            if env_state == "attack":
                attack_samples = int(0.01 * SAMPLE_RATE)
                if frames < attack_samples:
                    envelope[:frames] = np.linspace(0, 1, frames)
                else:
                    envelope[:attack_samples] = np.linspace(0, 1, attack_samples)
            
            mixed += tone * envelope * self.volume / len(self.active_notes) if self.active_notes else 0
        
        # Remove released notes
        for note in notes_to_remove:
            del self.active_notes[note]
        
        # Soft clipping
        mixed = np.tanh(mixed * 2) / 2
        outdata[:] = mixed.reshape(-1, 1)

# ─── Piano UI ───────────────────────────────────────────────────────────────
class PianoKey:
    def __init__(self, note, x, y, width, height, is_black=False):
        self.note = note
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.is_black = is_black
        self.pressed = False
        self.rect = pygame.Rect(x, y, width, height)
        
    def draw(self, surface):
        color = PRESSED_WHITE if self.pressed and not self.is_black else \
                PRESSED_BLACK if self.pressed else \
                BLACK_KEY if self.is_black else WHITE_KEY
        
        pygame.draw.rect(surface, color, self.rect, border_radius=3)
        
        # Border
        border_color = HIGHLIGHT if self.pressed else (60, 60, 80)
        pygame.draw.rect(surface, border_color, self.rect, 2, border_radius=3)

# ─── Synth UI ───────────────────────────────────────────────────────────────
class SynthUI:
    def __init__(self):
        pygame.init()
        pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1)
        
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Cardputer Polyphonic Synth")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 32)
        self.small_font = pygame.font.Font(None, 24)
        
        # Audio
        self.synth = PolySynth()
        self.stream = sd.OutputStream(
            samplerate=SAMPLE_RATE,
            blocksize=AUDIO_BUFFER,
            channels=1,
            callback=self.synth.audio_callback
        )
        self.stream.start()
        
        # Notes: C4 to C6 (2 octaves)
        self.octave = 4
        self.keys = self.create_keys()
        self.active_notes = set()
        
        # UI state
        self.waveform = "sawtooth"
        self.volume = 50
        self.show_waveform_menu = False
        
    def create_keys(self):
        keys = []
        white_width = 50
        white_height = 180
        black_width = 30
        black_height = 110
        
        white_notes = ['C', 'D', 'E', 'F', 'G', 'A', 'B']
        black_notes = {'C': 'C#', 'D': 'D#', 'F': 'F#', 'G': 'G#', 'A': 'A#'}
        
        white_x = 50
        white_idx = 0
        
        for octave in range(self.octave, self.octave + 2):
            for note in white_notes:
                key = PianoKey(
                    f"{note}{octave}",
                    white_x, 200, white_width, white_height, False
                )
                keys.append(key)
                white_x += white_width + 5
                white_idx += 1
                
                # Add black key if applicable
                if note in black_notes:
                    black_key = PianoKey(
                        f"{black_notes[note]}{octave}",
                        white_x - black_width + 5, 200, black_width, black_height, True
                    )
                    keys.append(black_key)
        
        return keys
    
    def note_name_to_midi(self, note):
        notes = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
        sharps = {'C#': 1, 'D#': 3, 'F#': 6, 'G#': 8, 'A#': 10}
        
        if '#' in note:
            note_name, octave = note.split('#')
            midi = 12 * (int(octave) + 1) + sharps.get(note_name, 0)
        else:
            note_name, octave = note[:-1], int(note[-1])
            midi = 12 * (octave + 1) + notes.get(note_name, 0)
        
        return midi
    
    def play_note(self, note):
        if note not in self.active_notes:
            self.active_notes.add(note)
            freq = self.synth.note_to_freq(self.note_to_midi(note))
            self.synth.active_notes[note] = (freq, time.time(), "attack")
            
            for key in self.keys:
                if key.note == note:
                    key.pressed = True
                    break
    
    def release_note(self, note):
        if note in self.active_notes:
            self.active_notes.discard(note)
            if note in self.synth.active_notes:
                freq, start, _ = self.synth.active_notes[note]
                self.synth.active_notes[note] = (freq, start, "released")
            
            for key in self.keys:
                if key.note == note:
                    key.pressed = False
                    break
    
    def draw_waveform_selector(self):
        # Draw waveform options
        waveforms = ["sine", "square", "sawtooth", "triangle"]
        x = 50
        y = 420
        
        for wave in waveforms:
            color = HIGHLIGHT if wave == self.waveform else TEXT_COLOR
            label = self.small_font.render(wave, True, color)
            self.screen.blit(label, (x, y))
            x += 100
    
    def draw_volume_slider(self):
        # Volume slider
        x, y, w, h = 500, 420, 150, 20
        pygame.draw.rect(self.screen, PANEL_COLOR, (x, y, w, h), border_radius=5)
        
        fill_w = int(w * self.volume / 100)
        pygame.draw.rect(self.screen, ACCENT_COLOR, (x, y, fill_w, h), border_radius=5)
        
        label = self.small_font.render(f"Volume: {self.volume}%", True, TEXT_COLOR)
        self.screen.blit(label, (x, y - 20))
    
    def draw_octave_selector(self):
        # Octave display and controls
        x = 680
        y = 420
        
        label = self.small_font.render(f"Octave: {self.octave}", True, TEXT_COLOR)
        self.screen.blit(label, (x, y))
        
        # Simple text controls
        left = self.small_font.render("<", True, HIGHLIGHT)
        right = self.small_font.render(">", True, HIGHLIGHT)
        self.screen.blit(left, (x - 25, y))
        self.screen.blit(right, (x + 95, y))
    
    def draw(self):
        self.screen.fill(BG_COLOR)
        
        # Title bar
        title = self.font.render("Polyphonic Synth", True, TEXT_COLOR)
        self.screen.blit(title, (50, 30))
        
        subtitle = self.small_font.render("Click keys to play • Supports multiple notes", True, (120, 120, 150))
        self.screen.blit(subtitle, (50, 65))
        
        # Draw piano keys
        for key in self.keys:
            key.draw(self.screen)
        
        # Draw controls
        self.draw_waveform_selector()
        self.draw_volume_slider()
        self.draw_octave_selector()
        
        # Instructions
        instr = self.small_font.render("Press ESC to quit", True, (100, 100, 120))
        self.screen.blit(instr, (50, 460))
        
        pygame.display.flip()
    
    def handle_click(self, pos):
        for key in self.keys:
            if key.rect.collidepoint(pos):
                self.play_note(key.note)
                return True
        return False
    
    def handle_release(self, pos):
        for key in self.keys:
            if key.rect.collidepoint(pos):
                self.release_note(key.note)
                return True
        return False
    
    def run(self):
        running = True
        mouse_down = False
        
        while running:
            self.clock.tick(60)
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    
                    # Keyboard mapping (like a real piano)
                    key_map = {
                        pygame.K_a: 'C4', pygame.K_w: 'C#4',
                        pygame.K_s: 'D4', pygame.K_e: 'D#4',
                        pygame.K_d: 'E4',
                        pygame.K_f: 'F4', pygame.K_t: 'F#4',
                        pygame.K_g: 'G4', pygame.K_y: 'G#4',
                        pygame.K_h: 'A4', pygame.K_u: 'A#4',
                        pygame.K_j: 'B4',
                        pygame.K_k: 'C5', pygame.K_o: 'C#5',
                        pygame.K_l: 'D5', pygame.K_p: 'D#5',
                        pygame.K_SEMICOLON: 'E5',
                    }
                    
                    if event.key in key_map:
                        self.play_note(key_map[event.key])
                    
                    # Waveform selection
                    if event.key == pygame.K_1:
                        self.waveform = "sine"
                    elif event.key == pygame.K_2:
                        self.waveform = "square"
                    elif event.key == pygame.K_3:
                        self.waveform = "sawtooth"
                    elif event.key == pygame.K_4:
                        self.waveform = "triangle"
                    
                    # Volume
                    elif event.key == pygame.K_EQUALS and self.volume < 100:
                        self.volume += 5
                    elif event.key == pygame.K_MINUS and self.volume > 0:
                        self.volume -= 5
                
                elif event.type == pygame.KEYUP:
                    key_map = {
                        pygame.K_a: 'C4', pygame.K_w: 'C#4',
                        pygame.K_s: 'D4', pygame.K_e: 'D#4',
                        pygame.K_d: 'E4',
                        pygame.K_f: 'F4', pygame.K_t: 'F#4',
                        pygame.K_g: 'G4', pygame.K_y: 'G#4',
                        pygame.K_h: 'A4', pygame.K_u: 'A#4',
                        pygame.K_j: 'B4',
                        pygame.K_k: 'C5', pygame.K_o: 'C#5',
                        pygame.K_l: 'D5', pygame.K_p: 'D#5',
                        pygame.K_SEMICOLON: 'E5',
                    }
                    
                    if event.key in key_map:
                        self.release_note(key_map[event.key])
                
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:  # Left click
                        mouse_down = True
                        self.handle_click(event.pos)
                
                elif event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1:
                        mouse_down = False
                        self.handle_release(event.pos)
            
            # Handle mouse being held down
            if mouse_down:
                pos = pygame.mouse.get_pos()
                self.handle_click(pos)
            
            self.draw()
        
        self.stream.stop()
        pygame.quit()

if __name__ == "__main__":
    SynthUI().run()
