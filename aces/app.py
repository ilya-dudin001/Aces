"""Главный цикл, ввод и менеджер сцен."""
import math
import sys
import pygame

from .config import W, H, FPS, TITLE
from . import font, audio, assets
from .save import Save
from . import ui

KEYMAP = {
    "up": (pygame.K_UP, pygame.K_w),
    "down": (pygame.K_DOWN, pygame.K_s),
    "left": (pygame.K_LEFT, pygame.K_a),
    "right": (pygame.K_RIGHT, pygame.K_d),
    "confirm": (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_z),
    "back": (pygame.K_ESCAPE, pygame.K_BACKSPACE),
    "fire": (pygame.K_SPACE, pygame.K_z, pygame.K_j),
    "strike": (pygame.K_x, pygame.K_k, pygame.K_b),
    "wep": (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_l),
    "pause": (pygame.K_ESCAPE, pygame.K_p),
    "tab_l": (pygame.K_q, pygame.K_PAGEUP),
    "tab_r": (pygame.K_e, pygame.K_PAGEDOWN),
    "alt": (pygame.K_TAB,),
    "roll": (pygame.K_c, pygame.K_v),
}
PAD = {"confirm": (0,), "back": (1,), "fire": (0, 2), "strike": (1, 3), "wep": (4, 5), "pause": (7, 6),
       "tab_l": (4,), "tab_r": (5,), "alt": (3,), "roll": (3,)}


class Input:
    def __init__(self):
        self.down_keys = set()
        self.pressed_actions = set()
        self.mouse = None
        self.click = False
        self.rclick = False
        self.mouse_held = False
        self.wheel = 0
        self.mouse_moved = False
        self.joy = None
        self.text = ""
        self._pad_prev = set()
        self._hat_prev = (0, 0)
        self.map_pos = lambda p: p  # окно -> холст (задаёт Display)
        self.init_joy()

    def init_joy(self):
        try:
            pygame.joystick.init()
            if pygame.joystick.get_count() > 0:
                self.joy = pygame.joystick.Joystick(0)
                self.joy.init()
        except pygame.error:
            self.joy = None

    def begin(self):
        self.pressed_actions.clear()
        self.click = False
        self.rclick = False
        self.wheel = 0
        self.mouse_moved = False

    def event(self, e):
        if e.type == pygame.KEYDOWN:
            for act, keys in KEYMAP.items():
                if e.key in keys:
                    self.pressed_actions.add(act)
        elif e.type == pygame.MOUSEBUTTONDOWN:
            self.mouse = self.map_pos(e.pos)
            if e.button == 1:
                self.click = True
                self.mouse_held = True
            elif e.button == 3:
                self.rclick = True
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.mouse_held = False
        elif e.type == pygame.MOUSEMOTION:
            self.mouse = self.map_pos(e.pos)
            self.mouse_moved = True
        elif e.type == pygame.MOUSEWHEEL:
            self.wheel = e.y
        elif e.type == pygame.JOYDEVICEADDED and self.joy is None:
            self.init_joy()

    def poll_pad(self):
        if not self.joy:
            return
        try:
            now = {i for i in range(self.joy.get_numbuttons()) if self.joy.get_button(i)}
            for act, btns in PAD.items():
                if any(b in now and b not in self._pad_prev for b in btns):
                    self.pressed_actions.add(act)
            self._pad_prev = now
            if self.joy.get_numhats():
                hx, hy = self.joy.get_hat(0)
                px, py = self._hat_prev
                if hx == -1 and px != -1:
                    self.pressed_actions.add("left")
                if hx == 1 and px != 1:
                    self.pressed_actions.add("right")
                if hy == 1 and py != 1:
                    self.pressed_actions.add("up")
                if hy == -1 and py != -1:
                    self.pressed_actions.add("down")
                self._hat_prev = (hx, hy)
        except pygame.error:
            self.joy = None

    def pressed(self, act):
        return act in self.pressed_actions

    def held(self, act):
        keys = pygame.key.get_pressed()
        if any(keys[k] for k in KEYMAP.get(act, ())):
            return True
        if self.joy:
            try:
                return any(self.joy.get_button(b) for b in PAD.get(act, ()) if b < self.joy.get_numbuttons())
            except pygame.error:
                return False
        return False

    def axis(self):
        keys = pygame.key.get_pressed()
        dx = (1 if any(keys[k] for k in KEYMAP["right"]) else 0) - (1 if any(keys[k] for k in KEYMAP["left"]) else 0)
        dy = (1 if any(keys[k] for k in KEYMAP["down"]) else 0) - (1 if any(keys[k] for k in KEYMAP["up"]) else 0)
        if self.joy:
            try:
                ax = self.joy.get_axis(0)
                ay = self.joy.get_axis(1)
                if abs(ax) > 0.25:
                    dx = ax
                if abs(ay) > 0.25:
                    dy = ay
                if self.joy.get_numhats():
                    hx, hy = self.joy.get_hat(0)
                    if hx:
                        dx = hx
                    if hy:
                        dy = -hy
            except pygame.error:
                pass
        return dx, dy


class Scene:
    music = None

    def __init__(self, app):
        self.app = app
        self.t = 0.0

    def enter(self):
        if self.music:
            audio.music(self.music)

    def update(self, dt, inp):
        pass

    def draw(self, surf):
        pass


def _dpi_aware():
    """Windows 10/11: отключаем растягивание окна системой (иначе при 125–150% всё мыльное)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


class Display:
    """Вывод внутреннего холста W×H в окно любого размера.

    * целочисленное масштабирование (чёткие квадратные пиксели) с полями;
    * если целый множитель не помещается — «sharp bilinear»: сначала nearest
      до ближайшего большего целого, затем плавное уменьшение до размера окна.
      Пиксели остаются резкими, но без неровной ширины столбцов;
    * пропорции всегда сохраняются, объекты не растягиваются.
    """

    def __init__(self, fullscreen=False, mode="integer"):
        self.mode = mode
        self.fullscreen = False
        self.windowed_size = self._default_window()
        self.window = None
        self.rect = pygame.Rect(0, 0, W, H)
        self.scale = 1.0
        self._big = None
        self._open(self.windowed_size, False)
        if fullscreen:
            self.set_fullscreen(True)

    @staticmethod
    def _desktop():
        try:
            sizes = pygame.display.get_desktop_sizes()
            if sizes:
                return sizes[0]
        except Exception:
            pass
        info = pygame.display.Info()
        return info.current_w or 1280, info.current_h or 720

    def _default_window(self):
        dw, dh = self._desktop()
        # место под панель задач и заголовок окна
        aw, ah = dw - 40, dh - 110
        k = max(1, min(aw // W, ah // H))
        if k >= 2:
            return W * k, H * k
        f = min(aw / W, ah / H)
        return max(W, int(W * f)), max(H, int(H * f))

    def _open(self, size, full):
        flags = pygame.FULLSCREEN if full else pygame.RESIZABLE
        if full:
            size = self._desktop()
        # Без vsync: в pygame-ce vsync у окна без SCALED/OPENGL создаёт SDL_Renderer,
        # который на Windows перехватывает вывод — окно остаётся чёрным.
        # Темп кадров держит clock.tick(FPS).
        self.window = pygame.display.set_mode(size, flags)
        self.fullscreen = full
        self.layout()

    def layout(self):
        ww, wh = self.window.get_size()
        ki = min(ww // W, wh // H)
        # целый множитель ×1 на большом окне даёт крошечную картинку — тогда «во всё окно»
        if self.mode == "integer" and (ki >= 2 or (ki == 1 and ww < W * 1.5 and wh < H * 1.5)):
            self.scale = float(ki)
        else:
            self.scale = max(0.25, min(ww / W, wh / H))
        sw, sh = int(W * self.scale), int(H * self.scale)
        self.rect = pygame.Rect((ww - sw) // 2, (wh - sh) // 2, sw, sh)
        self._big = None

    def resized(self, size):
        if not self.fullscreen:
            self.windowed_size = (max(W // 2, size[0]), max(H // 2, size[1]))
        self.layout()

    def set_fullscreen(self, on):
        if on == self.fullscreen:
            return
        if on:
            self.windowed_size = self.window.get_size()
        self._open(self.windowed_size, on)

    def map_pos(self, pos):
        x = (pos[0] - self.rect.x) / self.scale
        y = (pos[1] - self.rect.y) / self.scale
        return int(max(0, min(W - 1, x))), int(max(0, min(H - 1, y)))

    def present(self, canvas):
        win = self.window
        r = self.rect
        if r.x or r.y:
            win.fill((0, 0, 0))
        if self.scale == 1.0:
            win.blit(canvas, r.topleft)
        elif self.scale == int(self.scale):
            if self._big is None or self._big.get_size() != r.size:
                self._big = pygame.Surface(r.size)
            pygame.transform.scale(canvas, r.size, self._big)
            win.blit(self._big, r.topleft)
        else:
            k = math.ceil(self.scale)
            if self._big is None or self._big.get_size() != (W * k, H * k):
                self._big = pygame.Surface((W * k, H * k))
            pygame.transform.scale(canvas, (W * k, H * k), self._big)
            win.blit(pygame.transform.smoothscale(self._big, r.size), r.topleft)
        pygame.display.flip()


class App:
    def __init__(self):
        _dpi_aware()
        try:
            pygame.mixer.pre_init(audio.SR, -16, 2, 512, allowedchanges=0)
        except TypeError:
            pygame.mixer.pre_init(audio.SR, -16, 2, 512)
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.career = Save()
        self.save = self.career
        self._sandbox = None
        st = self.save.d["settings"]
        self.display = Display(bool(st.get("fullscreen")), st.get("scale_mode", "integer"))
        self.window = self.display.window
        self._set_icon()
        pygame.mouse.set_visible(True)
        self.canvas = pygame.Surface((W, H))
        self.clock = pygame.time.Clock()
        self.inp = Input()
        self.inp.map_pos = self.display.map_pos
        font.init()
        audio.init()
        audio.set_volumes(st["sfx"], st["music"])
        self.scene = None
        self.next_scene = None
        self.fade = 0.0
        self.fade_dir = 0
        self.running = True
        self.t = 0.0
        self._fade_ov = pygame.Surface((W, H))

    def _set_icon(self):
        try:
            from .gfx import planes, plane_specs
            sp = planes.render(plane_specs.PLAYER["spitfire"])
            ic = pygame.Surface((32, 32), pygame.SRCALPHA)
            s = sp.get(0, 0)
            ic.blit(s, ((32 - s.get_width()) // 2, (32 - s.get_height()) // 2))
            pygame.display.set_icon(ic)
        except Exception:
            pass

    def loading(self):
        def progress(frac, text):
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
            c = self.canvas
            c.fill(ui.BG)
            font.HUGE.draw(c, "АСЫ НЕБА", W // 2, 120, ui.YELLOW, align="center")
            font.BIG.draw(c, "1944", W // 2, 150, ui.WHITE, align="center")
            ui.bar(c, W // 2 - 120, 220, 240, 8, frac, ui.YELLOW)
            font.FONT.draw(c, text, W // 2, 236, ui.GREY, align="center")
            self.display.present(c)

        assets.load(progress)
        progress(1.0, "Настройка музыки...")
        audio.prewarm()

    def switch(self, scene, fade=True):
        if not fade or self.scene is None:
            self.scene = scene
            scene.enter()
            return
        self.next_scene = scene
        self.fade_dir = 1

    def toggle_fullscreen(self):
        st = self.save.d["settings"]
        st["fullscreen"] = not self.display.fullscreen
        self.display.set_fullscreen(st["fullscreen"])
        self.window = self.display.window
        self.save.write()

    # --- режимы: карьера / песочница ---
    @property
    def in_sandbox(self):
        return self.save is not self.career

    def set_mode(self, sandbox):
        """Переключает активный профиль. Настройки (звук, экран) общие."""
        from .save import Save
        self.save.write()
        if sandbox:
            if self._sandbox is None:
                self._sandbox = Save(sandbox=True)
            self._sandbox.d["settings"] = self.career.d["settings"]
            self.save = self._sandbox
        else:
            self.save = self.career
        self.save.write()

    def quit(self):
        self.save.write()
        if self.save is not self.career:
            self.career.write()
        self.running = False

    def run(self, first_scene_factory):
        self.loading()
        self.switch(first_scene_factory(self), fade=False)
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 1 / 20)
            self.t += dt
            self.inp.begin()
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.quit()
                elif e.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
                    self.display.resized(self.display.window.get_size())
                    continue
                elif e.type == pygame.KEYDOWN and (e.key == pygame.K_F11 or
                                                    (e.key == pygame.K_RETURN and e.mod & pygame.KMOD_ALT)):
                    self.toggle_fullscreen()
                    continue
                self.inp.event(e)
            self.inp.poll_pad()
            if self.fade_dir == 0:
                self.scene.t += dt
                self.scene.update(dt, self.inp)
            self.scene.draw(self.canvas)
            if self.fade_dir:
                self.fade += dt * 4.0 * self.fade_dir
                if self.fade >= 1.0 and self.fade_dir == 1:
                    self.fade = 1.0
                    self.scene = self.next_scene
                    self.next_scene = None
                    self.scene.enter()
                    self.fade_dir = -1
                elif self.fade <= 0.0 and self.fade_dir == -1:
                    self.fade = 0.0
                    self.fade_dir = 0
            if self.fade > 0:
                ov = self._fade_ov
                ov.fill((0, 0, 0))
                ov.set_alpha(int(255 * self.fade))
                self.canvas.blit(ov, (0, 0))
            self.display.present(self.canvas)
        pygame.quit()
