# esp32_timers_state_machine.py
# Integrated MultiTimer + state-machine for your stored ESP32 MicroPython program

from machine import SoftI2C, Pin
import time
import ws_gpio
from lcd_api import LcdApi
from i2c_lcd import I2cLcd

# ========================
# Setup the 2004A LCD Display
# ========================
I2C_ADDR = 0x27  # Try 0x27 (or 0x3F)
NUM_ROWS = 4  # 4 rows for a 2004A display
NUM_COLS = 20  # 20 columns

i2c = SoftI2C(scl=Pin(3), sda=Pin(39), freq=400000)
lcd = I2cLcd(i2c, I2C_ADDR, NUM_ROWS, NUM_COLS)

# ------------------------
# LCD helper functions (kept from your original)
# ------------------------
def first_lcd_menu():
    lcd.clear()
    lcd.move_to(0, 0)
    lcd.putstr("To Set Timers \n\n")
    lcd.move_to(0, 1)
    lcd.putstr("Press => Select <=\n\n")
    print("Controler is on")

def update_lcd_purge_on(purge_on):
    lcd.clear()
    lcd.putstr("=>Purge ON Timer\n\n")
    lcd.putstr(" Minutes ON: {:>3}".format(purge_on))

def update_lcd_purge_off(purge_off):
    lcd.clear()
    lcd.putstr("=>Purge OFF Timer\n\n")
    lcd.putstr(" Minutes OFF: {:>3}".format(purge_off))

def update_lcd_purge_cycles_count(purge_count_cycle):
    lcd.clear()
    lcd.putstr("=>Purge Cycles Count\n\n")
    lcd.putstr(" Numbers of cycles: {:>3} ".format(purge_count_cycle))

def update_lcd_mixer_timer(mixer_on):
    lcd.clear()
    lcd.putstr("=>Set Mixer Timer\n\n")
    lcd.putstr("Mixer On: {:>3}".format(mixer_on))

def update_lcd_sample_timer(sample_interval):
    lcd.clear()
    lcd.putstr("=>Set sample intervals \n\n")
    lcd.putstr("Time: {:>3}".format(sample_interval))

def update_lcd_count(cnt):
    lcd.clear()
    lcd.putstr("=> Mode: Cycles\n\n")
    lcd.putstr("  Cycles: {:>3}".format(cnt))

def update_lcd_time(delay_s):
    lcd.clear()
    lcd.putstr("=> Mode: Time\n\n")
    lcd.putstr("  Delay: {:.1f}s".format(delay_s))

def update_lcd_working(cycles_left, total, delay_s):
    lcd.clear()
    lcd.putstr("*** DISPENSING ***\n")
    lcd.putstr("Cycles: {}/{}\n".format(total - cycles_left + 1, total))
    lcd.putstr("Delay: {:.1f}s".format(delay_s))

def update_lcd_three_timers(t1_min, t2_min, t3_min):
    lcd.clear()
    lcd.move_to(0, 0)
    lcd.putstr("== ACTIVE TIMERS ==")
    lcd.move_to(0, 1)
    lcd.putstr("Purge ON : {:>3} min".format(t1_min))
    lcd.move_to(0, 2)
    lcd.putstr("Mixer ON: {:>3} min".format(t2_min))
    lcd.move_to(0, 3)
    lcd.putstr("Sample: {:>3} min".format(t3_min))

def update_lcd_finished():
    lcd.clear()
    lcd.putstr("** FINISHED **\n")
    lcd.putstr("Press Select\n")
    lcd.putstr("to return menu")

# ========================
# Relay and Button Setup
# ========================
gpio = ws_gpio.GPIO()

class Relay():
    def __init__(self):
        self.flags = [False] * 6
        
        
        
    def start_production(self):
        gpio.GPIO_PIN_CH1.value(1)
        gpio.GPIO_PIN_CH2.value(1)
        gpio.Buzzer_PWM(100)
        

    def purging_on(self):
        #  CH1 uses static delay; CH2 uses variable delay;
        gpio.GPIO_PIN_CH1.value(1)
    
    
    def purging_off(self):
        
        gpio.GPIO_PIN_CH1.value(0)
        
     
    def mixer_on(self):
         gpio.GPIO_PIN_CH2.value(1)
        
        
    def mixer_off(self):
        
        gpio.GPIO_PIN_CH2.value(0)

    def sample_signal(self):
    
       gpio.Buzzer_PWM(100)
       
       
       
       

relay = Relay()

# Buttons
mode_button = Pin(7, Pin.IN, Pin.PULL_UP)     # Switch between modes
relay_button = Pin(8, Pin.IN, Pin.PULL_UP)    # Start / Stop sequence (Select)
decrease_button = Pin(9, Pin.IN, Pin.PULL_UP) # “–”
increase_button = Pin(10, Pin.IN, Pin.PULL_UP) # “+”

def debounce(pin, delay_ms=50):
    if pin.value() == 0:  # button pressed (active low)
        start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), start) < delay_ms:
            if pin.value() != 0:
                return False  # bounced back up
        return True
    return False

def wait_for_button_release(pin):
    while pin.value() == 0:
        time.sleep_ms(10)

# ========================
# MultiTimer engine (integrated + small management helpers)
# ========================
class MultiTimer:
    class TimerItem:
        def __init__(self, duration_s, callback, repeat=False):
            self.duration = duration_s
            self.callback = callback
            self.repeat = repeat
            self.next_trigger = time.time() + duration_s
            self.active = True

    def __init__(self):
        self.timers = []

    def add_timer(self, duration_s, callback, repeat=False):
        """Create a timer that fires after duration_s seconds. Returns the TimerItem."""
        t = MultiTimer.TimerItem(duration_s, callback, repeat)
        self.timers.append(t)
        return t

    def remove_timer(self, timer_item):
        """Remove a specific TimerItem (cancel)."""
        if timer_item in self.timers:
            self.timers.remove(timer_item)

    def clear(self):
        """Cancel all timers."""
        self.timers.clear()

    def update(self):
        """Must be called frequently in your main loop."""
        current = time.time()
        fired = []
        for t in self.timers:
            if not t.active:
                fired.append(t)
                continue
            if current >= t.next_trigger:
                try:
                    t.callback()
                except Exception as e:
                    print("Timer callback error:", e)
                if t.repeat:
                    # schedule next
                    t.next_trigger = current + t.duration
                else:
                    # mark for removal
                    t.active = False
                    fired.append(t)
        # remove any inactive timers
        for t in fired:
            if t in self.timers:
                self.timers.remove(t)

# Instantiate the timer engine
timers = MultiTimer()

# ========================
# Application state & defaults
# ========================
NUM_MODES = 5
delay_s = 3.5  # default relay-on time (used by relay_sequence if invoked)
purge_on = 2          # minutes
purge_off = 3         # minutes
purge_count_cycle = 5  # stored, unused by state machine but still modifiable
mode = -1
mixer_on = 5          # minutes
sample_interval = 4   # minutes
purge_cycles_completed = 0

is_running = False  # True while sequence active
purge_phase = None  # "ON" or "OFF" during a purge cycle
purge_done = False
mixer_done = False

# Keep references to key timers so we can inspect/cancel them
t_purge = None
t_purge_off = None
t_mixer = None
t_sample = None

# ========================
# Timer callbacks and state-machine helpers
# ========================
def _current_minutes_remaining(timer_item):
    if not timer_item:
        return 0
    rem = timer_item.next_trigger - time.time()
    if rem < 0:
        return 0
    return int((rem + 59) // 60)  # round up to whole minutes

def purge_on_finished():
    global purge_phase, t_purge_off
    print("Purge ON finished → scheduling Purge OFF")

    purge_phase = "OFF"
    relay.purging_off()


    # schedule purge OFF (one-shot)
    t_purge_off = timers.add_timer(purge_off * 60, purge_off_finished, repeat=False)


def purge_off_finished():
    global purge_phase, t_purge, purge_cycles_completed, purge_done
    print("Purge OFF finished")
    
    relay.purging_on()
    # Increase cycle counter after OFF completes
    purge_cycles_completed += 1
    print("Cycle completed: {}/{}".format(purge_cycles_completed, purge_count_cycle))

    # If cycles reached limit, purge is finished
    if purge_cycles_completed >= purge_count_cycle:
        purge_done = True
        print("Purge loop finished completely")
        _maybe_finish_sequence()
        return

    # Otherwise schedule the next ON → OFF cycle
    purge_phase = "ON"
    print("Scheduling next Purge ON")
    t_purge = timers.add_timer(purge_on * 60, purge_on_finished, repeat=False)


def mixer_finished():
    global mixer_done
    relay.mixer_off()
    print("Mixer finished")
    mixer_done = True
    _maybe_finish_sequence()

def sample_event():
    # This is called every `sample_interval` minutes while running
    print("Sample event fired")
    # place sampling action or relay action here if needed
    # For example, you could call relay.relay_sequence(delay_s) or toggle a pin
    # relay.relay_sequence(delay_s)
    # We keep it simple: show a quick LCD flash (or do other actions)
    # For now, just print; LCD will be updated by main loop.
    relay.sample_signal()
    

def _maybe_finish_sequence():
    """Check if sequence completion condition met (purge both phases done AND mixer done)."""
    if purge_done and mixer_done:
        print("Purge and mixer done -> stopping sequence")
        _stop_sequence()

def _stop_sequence():
    global is_running, purge_phase, purge_done, mixer_done
    # cancel any remaining timers (including repeating sample)
    timers.clear()
    is_running = False
    purge_phase = None
    purge_done = False
    mixer_done = False

    # Update LCD to finished state
    update_lcd_finished()

# ========================
# Start / control functions
# ========================
def start_sequence():
    """Start the whole sequence: purge ON -> purge OFF, mixer once, sample repeating."""
    global is_running, purge_phase, purge_done, mixer_done
    global t_purge, t_purge_off, t_mixer, t_sample
    purge_done = False
    
    relay.start_production()
    
    if is_running:
        print("Sequence already running")
        return

    # reset flags
    is_running = True
    purge_phase = "ON"
    purge_done = False
    mixer_done = False
    purge_done = False
    purge_cycles_completed = 0    # reset cycle counter


    # clear any existing timers
    timers.clear()

    # schedule purge ON (one-shot)
    t_purge = timers.add_timer(purge_on * 60, purge_on_finished, repeat=False)

    # schedule mixer (one-shot)
    t_mixer = timers.add_timer(mixer_on * 60, mixer_finished, repeat=False)

    # schedule sample (repeating)
    t_sample = timers.add_timer(sample_interval * 60, sample_event, repeat=True)

    print("Sequence started: purge ON for {} min, mixer {} min, sample every {} min".format(
        purge_on, mixer_on, sample_interval
    ))

# ========================
# Ensure mode button not pressed at boot
# ========================
time.sleep_ms(300)
while mode_button.value() == 0:
    pass

# Show first menu
first_lcd_menu()
print(mode)

# ========================
# Main Loop (non-blocking)
# ========================
lcd_update_tick = 0
LCD_UPDATE_PERIOD_MS = 1000  # update LCD about once per second while running

while True:
    # update timers (must run frequently)
    timers.update()

    # --------------------
    # Button handling (only allowed when not running for changing settings)
    # --------------------
    if not is_running and debounce(mode_button):
        mode = (mode + 1) % NUM_MODES
        print("Mode ->", mode)

        if mode == 0:
            update_lcd_purge_on(purge_on)
            print(" Set Purging Timer ON")
        elif mode == 1:
            update_lcd_purge_off(purge_off)
            print("Set Purging Timer OFF")
        elif mode == 2:
            update_lcd_purge_cycles_count(purge_count_cycle)
            print("Set Purging Cycles Count")
        elif mode == 3:
            update_lcd_mixer_timer(mixer_on)
            print("Set Mixer Timer")
        elif mode == 4:
            update_lcd_sample_timer(sample_interval)
            print("Set Sampling Intervals")

        wait_for_button_release(mode_button)

    if not is_running and debounce(increase_button):
        if mode == 0:
            purge_on += 1
            update_lcd_purge_on(purge_on)
            print("Purge ON time →", purge_on)
        elif mode == 1:
            purge_off += 1
            update_lcd_purge_off(purge_off)
            print("Purge OFF time →", purge_off)
        elif mode == 2:
            purge_count_cycle += 1
            update_lcd_purge_cycles_count(purge_count_cycle)
            print("Purge Cycles →", purge_count_cycle)
        elif mode == 3:
            mixer_on += 1
            update_lcd_mixer_timer(mixer_on)
            print("Mixer time ON →", mixer_on)
        elif mode == 4:
            sample_interval += 1
            update_lcd_sample_timer(sample_interval)
            print("Sampling Intervals →", sample_interval)

        wait_for_button_release(increase_button)

    if not is_running and debounce(decrease_button):
        if mode == 0:
            if purge_on > 0:
                purge_on -= 1
            update_lcd_purge_on(purge_on)
            print("Purge ON time →", purge_on)
        elif mode == 1:
            if purge_off > 0:
                purge_off -= 1
            update_lcd_purge_off(purge_off)
            print("Purge OFF time →", purge_off)
        elif mode == 2:
            if purge_count_cycle > 0:
                purge_count_cycle -= 1
            update_lcd_purge_cycles_count(purge_count_cycle)
            print("Purge Cycles →", purge_count_cycle)
        elif mode == 3:
            if mixer_on > 0:
                mixer_on -= 1
            update_lcd_mixer_timer(mixer_on)
            print("Mixer time ON →", mixer_on)
        elif mode == 4:
            if sample_interval > 0:
                sample_interval -= 1
            update_lcd_sample_timer(sample_interval)
            print("Sampling Intervals →", sample_interval)

        wait_for_button_release(decrease_button)

    # --------------------
    # Start / Stop sequence using relay_button (Select)
    # - Short press to start when idle
    # - While running pressing it will cancel the sequence
    # --------------------
    if debounce(relay_button):
        if not is_running:
            # start
            start_sequence()
        else:
            # cancel running sequence
            print("User requested cancel -> stopping sequence")
            _stop_sequence()
        wait_for_button_release(relay_button)

    # --------------------
    # LCD live updates while running
    # --------------------
    if is_running:
        # throttle LCD updates to once per second (to reduce flicker)
        now_ms = time.ticks_ms()
        if time.ticks_diff(now_ms, lcd_update_tick) >= LCD_UPDATE_PERIOD_MS:
            lcd_update_tick = now_ms

            # compute remaining minutes for purge ON (or purge OFF if in OFF phase)
            if purge_phase == "ON":
                purge_min = _current_minutes_remaining(t_purge)
            elif purge_phase == "OFF":
                purge_min = _current_minutes_remaining(t_purge_off)
            else:
                purge_min = 0

            mixer_min = _current_minutes_remaining(t_mixer)
            sample_min = _current_minutes_remaining(t_sample)

            # Display on LCD
            update_lcd_three_timers(purge_min, mixer_min, sample_min)
    else:
        # when not running, show the main menu only if LCD is cleared or after finished screen
        # (we won't spam update the LCD here)
        pass

    # small sleep to yield CPU
    time.sleep_ms(50)