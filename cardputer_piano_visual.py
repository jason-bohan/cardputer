# --- The Final, Working, Feature-Complete Cardputer Piano ---
# Built on the stable "Bare Metal" engine. With VISUAL KEYBOARD now included!

import M5
from M5 import Widgets, Speaker
import time
from hardware import MatrixKeyboard

# --- NOTE DICTIONARY USING NUMBER CODES ---
NOTE_FREQS_BY_CODE = {
    122: 16.35, 115: 17.32, 120: 18.35, 100: 19.45, 99: 20.60,
    118: 21.83, 103: 23.12, 98: 24.50, 104: 25.96, 110: 27.50,
    106: 29.14, 109: 30.87,
}
CODE_TO_CHAR = {
    122: 'z', 115: 's', 120: 'x', 100: 'd', 99: 'c',
    118: 'v', 103: 'g', 98: 'b', 104: 'h', 110: 'n',
    106: 'j', 109: 'm'
}
KEY_NOTE_ORDER = [122, 115, 120, 100, 99, 118, 103, 98, 104, 110, 106, 109]

MAJOR_THIRD_RATIO, PERFECT_FIFTH_RATIO = 1.2599, 1.4983

# --- CONTROL SETTINGS ---
MIN_OCTAVE, MAX_OCTAVE, START_OCTAVE = 1, 7, 4
MIN_VOLUME, MAX_VOLUME, NORMAL_VOLUME = 0, 255, 128

# --- YOUR CALIBRATED CODES ARE IN! ---
KC_UP, KC_DOWN = 59, 46
KC_RIGHT, KC_LEFT = 47, 44
KC_SPACE, KC_PLUS, KC_MINUS = 32, 61, 45

# --- VISUAL KEYBOARD CONFIG ---
WHITE_KEY_WIDTH = 22
WHITE_KEY_HEIGHT = 80
BLACK_KEY_WIDTH = 14
BLACK_KEY_HEIGHT = 50
KEY_Y = 90
KEY_START_X = 15

# --- GLOBAL VARIABLES ---
current_octave, volume_val, chord_mode_active = START_OCTAVE, NORMAL_VOLUME, False
pressed_keys = set()
kb = None
lbl_vol, lbl_oct, lbl_key, lbl_chord = None, None, None, None

def setup():
    global kb, lbl_vol, lbl_oct, lbl_key, lbl_chord
    
    M5.begin()
    Widgets.fillScreen(0x000000)
    Speaker.begin()
    kb = MatrixKeyboard()
    Speaker.setVolume(volume_val)
    
    # --- Create the Text UI ---
    Widgets.Label("Cardputer Piano", 5, 5, 2.0, 0xFFCC00)
    lbl_vol = Widgets.Label("VOL:", 5, 35, 1.5, 0xFFFFFF)
    lbl_oct = Widgets.Label("OCT:", 5, 60, 1.5, 0xFFFFFF)
    lbl_key = Widgets.Label("KEY:", 5, 85, 1.5, 0x00FF00)
    lbl_chord = Widgets.Label("CHORD:", 160, 35, 1.5, 0x00CCFF)
    
    # Draw the visual keyboard
    draw_keyboard()
    update_ui("-", chord_mode_active)

def draw_keyboard():
    """Draw the piano keyboard background"""
    M5.Lcd.fillRect(KEY_START_X - 2, KEY_Y - 2, 
                    (WHITE_KEY_WIDTH + 2) * 7, WHITE_KEY_HEIGHT + 4, 0xFFFFFF)
    
    white_x = KEY_START_X
    for i in range(7):
        M5.Lcd.fillRect(white_x, KEY_Y, WHITE_KEY_WIDTH, WHITE_KEY_HEIGHT, 0xEEEEEE)
        M5.Lcd.drawRect(white_x, KEY_Y, WHITE_KEY_WIDTH, WHITE_KEY_HEIGHT, 0x888888)
        white_x += WHITE_KEY_WIDTH + 2
    
    # Draw black keys
    black_positions = [0, 1, 3, 4, 5]  # After C, D, F, G, A
    for pos in black_positions:
        bx = KEY_START_X + pos * (WHITE_KEY_WIDTH + 2) + WHITE_KEY_WIDTH - BLACK_KEY_WIDTH // 2
        M5.Lcd.fillRect(bx, KEY_Y, BLACK_KEY_WIDTH, BLACK_KEY_HEIGHT, 0x222222)
        M5.Lcd.drawRect(bx, KEY_Y, BLACK_KEY_WIDTH, BLACK_KEY_HEIGHT, 0x000000)

def highlight_key(code, pressed):
    """Highlight or unhighlight a key on the visual keyboard"""
    if code not in CODE_TO_CHAR:
        return
    
    idx = KEY_NOTE_ORDER.index(code)
    white_notes = [122, 120, 99, 118, 98, 110, 109]  # z, x, c, v, b, n, m
    black_notes = [115, 100, 103, 104, 106]  # s, d, g, h, j
    
    if code in white_notes:
        # It's a white key
        white_idx = white_notes.index(code)
        x = KEY_START_X + white_idx * (WHITE_KEY_WIDTH + 2)
        color = 0x66CCFF if pressed else 0xEEEEEE
        M5.Lcd.fillRect(x + 1, KEY_Y + 1, WHITE_KEY_WIDTH - 2, WHITE_KEY_HEIGHT - 2, color)
    
    elif code in black_notes:
        # It's a black key
        black_idx = black_notes.index(code)
        # Map to position after C, D, F, G, A
        pos_map = {0: 1, 1: 2, 2: 4, 3: 5, 4: 6}
        pos = pos_map[black_idx]
        x = KEY_START_X + pos * (WHITE_KEY_WIDTH + 2) + WHITE_KEY_WIDTH - BLACK_KEY_WIDTH // 2
        color = 0xFF6666 if pressed else 0x222222
        M5.Lcd.fillRect(x + 1, KEY_Y + 1, BLACK_KEY_WIDTH - 2, BLACK_KEY_HEIGHT - 2, color)

def update_ui(key_pressed, chord_mode):
    vol_pct = int((volume_val / 255) * 100)
    chord_status = "ON" if chord_mode else "OFF"
    
    lbl_vol.setText("VOL: {}%".format(vol_pct))
    lbl_oct.setText("OCT: {}".format(current_octave))
    lbl_key.setText("KEY: {}".format(key_pressed))
    lbl_chord.setText("CHORD: {}".format(chord_status))
    
    # Show octave on keyboard
    M5.Lcd.fillRect(200, 60, 80, 20, 0x000000)
    Widgets.Label("OCT {}".format(current_octave), 200, 60, 1.2, 0xFFCC00)

def play_note(freq, duration_ms):
    if freq > 0:
        Speaker.tone(int(freq), duration_ms)
        time.sleep(duration_ms / 1000)
    Speaker.tone(0, 0)

def loop():
    global current_octave, volume_val, chord_mode_active
    
    M5.update()
    key_code = kb.get_key()
    
    if key_code:
        # Clear previous highlights on key press
        for code in list(pressed_keys):
            highlight_key(code, False)
        pressed_keys.clear()
        
        key_for_display = str(key_code)
        
        # --- Handle All Keys By Number Code ---
        if key_code == KC_SPACE:
            chord_mode_active = not chord_mode_active
            time.sleep(0.2)
            
        elif key_code == KC_RIGHT and current_octave < MAX_OCTAVE:
            current_octave += 1
            time.sleep(0.2)
            
        elif key_code == KC_LEFT and current_octave > MIN_OCTAVE:
            current_octave -= 1
            time.sleep(0.2)
            
        elif (key_code == KC_UP or key_code == KC_PLUS) and volume_val < MAX_VOLUME:
            volume_val = min(MAX_VOLUME, volume_val + 15)
            Speaker.setVolume(volume_val)
            
        elif (key_code == KC_DOWN or key_code == KC_MINUS) and volume_val > MIN_VOLUME:
            volume_val = max(MIN_VOLUME, volume_val - 15)
            Speaker.setVolume(volume_val)
            
        # --- Handle Note Playing By Number Code ---
        elif key_code in NOTE_FREQS_BY_CODE:
            key_for_display = CODE_TO_CHAR[key_code]
            base_freq = NOTE_FREQS_BY_CODE[key_code]
            actual_f = int(base_freq * (2 ** current_octave))
            
            if chord_mode_active:
                third = int(actual_f * MAJOR_THIRD_RATIO)
                fifth = int(actual_f * PERFECT_FIFTH_RATIO)
                play_note(actual_f, 60)
                play_note(third, 60)
                play_note(fifth, 60)
                
                # Highlight all chord notes
                for freq in [actual_f, third, fifth]:
                    # Find matching key
                    for code, base in NOTE_FREQS_BY_CODE.items():
                        if int(base * (2 ** current_octave)) == freq:
                            highlight_key(code, True)
                            pressed_keys.add(code)
                            break
            else:
                play_note(actual_f, 100)
                highlight_key(key_code, True)
                pressed_keys.add(key_code)
            
            update_ui(key_for_display, chord_mode_active)
            
        else:
            update_ui("-", chord_mode_active)
    
    time.sleep(0.01)

if __name__ == '__main__':
    try:
        setup()
        while True:
            loop()
    except Exception as e:
        M5.Lcd.fillScreen(0xFF0000)
        M5.Lcd.print("FATAL ERROR:", 5, 5)
        M5.Lcd.print(str(e), 5, 25)